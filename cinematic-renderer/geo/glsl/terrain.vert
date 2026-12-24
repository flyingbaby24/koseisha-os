in vec2 uv; uniform mat4 vp; uniform sampler2D height; uniform float half_, swell; out vec3 w; out vec2 q;
void main(){ q = uv; vec2 p = (uv*2.-1.)*half_; float h = texture(height, uv).r; float edge = smoothstep(1., .80, max(abs(uv.x*2.-1.), abs(uv.y*2.-1.)));
  w = vec3(p.x, h*swell*edge-(1.-edge)*9.-6.*(1.-smoothstep(0., .36, h))-.02, p.y); gl_Position = vp*vec4(w, 1.); }
