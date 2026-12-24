in vec2 uv; out vec4 o; uniform sampler2D src; uniform vec2 step_; uniform float knee;
void main(){ vec3 s = vec3(0.); float k = 0.; for(int i=-3;i<=3;i++){ float g = exp(-float(i*i)*.18); s += min(texture(src, uv+step_*float(i)).rgb, vec3(6.))*g; k += g; } s /= k; o = vec4(max(s-knee, 0.), 1.); }
