in vec2 uvs; in vec4 ab; in vec4 prop; // ax az bx bz | ay by launch value ; prop2
in vec4 prop2; uniform mat4 vp; uniform float mirror, swell, settle; uniform sampler2D height; uniform float half_; uniform vec2 weight; out float s, side; flat out vec4 P; flat out vec4 P2; out float dist; out vec3 w;
float gnd(vec2 p){ return texture(height, p/(2.*half_)+.5).r*swell; }
vec3 pt(float s){ vec2 q = mix(ab.xy, ab.zw, s); float L = length(ab.zw-ab.xy); 
  if(prop2.x > .5){ return vec3(q.x, max(gnd(q), water)+.035, q.y); }
  float base = max(water, mix(water, gnd(q), settle)); float a = mix(prop.x, prop.y, s); return vec3(q.x, base+a+L*.115*4.*s*(1.-s), q.y); }
void main(){ s = uvs.x; side = uvs.y; vec3 p = pt(s), q = pt(s+.01); if(mirror > .5){ p.y = 2.*water-p.y; q.y = 2.*water-q.y; } vec4 A = vp*vec4(p,1.), B = vp*vec4(q,1.); 
  vec2 d = normalize((B.xy/max(B.w,.05)-A.xy/max(A.w,.05))*res+1e-5), n = vec2(-d.y, d.x); dist = A.w; float wd = clamp(26./max(A.w,1.), 1.0, 5.); A.xy += n*side*wd*2./res*A.w; gl_Position = A.w < .3 ? vec4(2,2,2,1) : A; P = prop; P2 = prop2; w = p; }
