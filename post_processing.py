"""
post_processing.py — GPU cinematic post-processing: multi-pass bloom,
chromatic aberration, vignette, color grading, space-warp distortion.
Uses ModernGL offscreen context. Intel HD compatible (GLSL 330).
"""
import moderngl
import numpy as np

_VERT = '''
#version 330
in vec2 in_pos;
in vec2 in_uv;
out vec2 uv;
void main() {
    gl_Position = vec4(in_pos, 0.0, 1.0);
    uv = in_uv;
}
'''

_BRIGHT_FRAG = '''
#version 330
uniform sampler2D tex;
in vec2 uv;
out vec4 fragColor;
void main() {
    vec3 c = texture(tex, uv).rgb;
    float lum = dot(c, vec3(0.2126, 0.7152, 0.0722));
    fragColor = vec4(c * smoothstep(0.35, 1.0, lum), 1.0);
}
'''

_KAWASE_FRAG = '''
#version 330
uniform sampler2D tex;
uniform vec2 texel_size;
uniform float offset;
in vec2 uv;
out vec4 fragColor;
void main() {
    vec2 o = texel_size * (offset + 0.5);
    vec4 c  = texture(tex, uv + vec2(-o.x, -o.y));
    c += texture(tex, uv + vec2( o.x, -o.y));
    c += texture(tex, uv + vec2(-o.x,  o.y));
    c += texture(tex, uv + vec2( o.x,  o.y));
    fragColor = c * 0.25;
}
'''

_FINAL_FRAG = '''
#version 330
uniform sampler2D scene_tex;
uniform sampler2D bloom_tex;
uniform float bloom_str;
uniform float time;
uniform vec2 distort_center;
uniform float distort_str;
in vec2 uv;
out vec4 fragColor;

vec3 chromaticAB(sampler2D t, vec2 c, float a) {
    return vec3(texture(t, c + vec2(a,0)).r,
                texture(t, c).g,
                texture(t, c - vec2(a,0)).b);
}

void main() {
    vec2 coord = uv;
    if (distort_str > 0.001) {
        vec2 d = coord - distort_center;
        float w = exp(-dot(d,d) * 60.0) * distort_str * 0.025;
        coord += normalize(d + 0.0001) * w;
    }
    vec3 scene = chromaticAB(scene_tex, coord, 0.0018);
    vec3 bloom = texture(bloom_tex, coord).rgb;
    vec3 color = scene + bloom * bloom_str;
    // color grade: cool shadows, warm highlights, crush blacks
    color = pow(color, vec3(0.94, 1.0, 1.06));
    color = (color - 0.5) * 1.12 + 0.5;
    color = max(color * 1.02 - 0.02, 0.0);
    // vignette
    vec2 vig = uv - 0.5;
    color *= 1.0 - dot(vig, vig) * 1.1;
    // subtle grain
    float g = fract(sin(dot(uv * time, vec2(12.9898,78.233))) * 43758.5);
    color += (g - 0.5) * 0.012;
    fragColor = vec4(clamp(color, 0.0, 1.0), 1.0);
}
'''


class PostProcessor:
    """GPU cinematic post-processing pipeline."""

    BLOOM_PASSES = 4

    def __init__(self, width: int, height: int):
        self.w, self.h = width, height
        self._ok = False
        try:
            self.ctx = moderngl.create_standalone_context()
            self._build(self.ctx)
            self._ok = True
        except Exception as e:
            print(f"[PostFX] GPU init failed: {e}")

    def _build(self, ctx):
        verts = np.array([-1,-1,0,0, 1,-1,1,0, -1,1,0,1, 1,1,1,1], dtype='f4')
        vbo = ctx.buffer(verts)

        self._p_bright = ctx.program(vertex_shader=_VERT, fragment_shader=_BRIGHT_FRAG)
        self._p_kawase = ctx.program(vertex_shader=_VERT, fragment_shader=_KAWASE_FRAG)
        self._p_final  = ctx.program(vertex_shader=_VERT, fragment_shader=_FINAL_FRAG)

        self._v_bright = ctx.vertex_array(self._p_bright, [(vbo, '2f 2f', 'in_pos', 'in_uv')])
        self._v_kawase = ctx.vertex_array(self._p_kawase, [(vbo, '2f 2f', 'in_pos', 'in_uv')])
        self._v_final  = ctx.vertex_array(self._p_final,  [(vbo, '2f 2f', 'in_pos', 'in_uv')])

        self._scene = ctx.texture((self.w, self.h), 3, dtype='f1')
        self._scene.filter = (moderngl.LINEAR, moderngl.LINEAR)

        bw, bh = self.w // 2, self.h // 2
        self._bw, self._bh = bw, bh

        self._bright_tex = ctx.texture((bw, bh), 3, dtype='f1')
        self._bright_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self._bright_fbo = ctx.framebuffer(color_attachments=[self._bright_tex])

        self._ping_tex = []
        self._ping_fbo = []
        for _ in range(2):
            t = ctx.texture((bw, bh), 3, dtype='f1')
            t.filter = (moderngl.LINEAR, moderngl.LINEAR)
            self._ping_tex.append(t)
            self._ping_fbo.append(ctx.framebuffer(color_attachments=[t]))

        self._out_tex = ctx.texture((self.w, self.h), 3, dtype='f1')
        self._out_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self._out_fbo = ctx.framebuffer(color_attachments=[self._out_tex])

    def process(self, frame: np.ndarray, t: float = 0.0,
                distort_pos=(None, None), distort_str: float = 0.0,
                bloom_str: float = 0.7) -> np.ndarray:
        if not self._ok:
            return frame
        rgb = np.ascontiguousarray(np.flip(frame, 0)[:, :, ::-1])
        self._scene.write(rgb.tobytes())

        # bright extract
        self._bright_fbo.use()
        self.ctx.viewport = (0, 0, self._bw, self._bh)
        self._scene.use(0)
        self._p_bright['tex'] = 0
        self._v_bright.render(moderngl.TRIANGLE_STRIP)

        # kawase bloom
        self._ping_fbo[0].use()
        self._bright_tex.use(0)
        self._p_kawase['tex'] = 0
        self._p_kawase['texel_size'] = (1.0 / self._bw, 1.0 / self._bh)
        self._p_kawase['offset'] = 0.0
        self._v_kawase.render(moderngl.TRIANGLE_STRIP)

        src = 0
        for i in range(self.BLOOM_PASSES):
            dst = 1 - src
            self._ping_fbo[dst].use()
            self._ping_tex[src].use(0)
            self._p_kawase['offset'] = float(i + 1)
            self._v_kawase.render(moderngl.TRIANGLE_STRIP)
            src = dst

        # final composite
        self._out_fbo.use()
        self.ctx.viewport = (0, 0, self.w, self.h)
        self._scene.use(0)
        self._ping_tex[src].use(1)
        f = self._p_final
        f['scene_tex'] = 0
        f['bloom_tex'] = 1
        f['bloom_str'] = bloom_str
        f['time'] = t
        if distort_pos[0] is not None:
            f['distort_center'] = (distort_pos[0] / self.w,
                                   1.0 - distort_pos[1] / self.h)
            f['distort_str'] = distort_str
        else:
            f['distort_str'] = 0.0
        self._v_final.render(moderngl.TRIANGLE_STRIP)

        raw = self._out_fbo.read(components=3)
        out = np.frombuffer(raw, dtype=np.uint8).reshape(self.h, self.w, 3)
        return np.ascontiguousarray(np.flip(out, 0)[:, :, ::-1])

    def cleanup(self):
        if self._ok:
            self.ctx.release()
