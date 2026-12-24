in vec2 corner; uniform mat4 vp; uniform vec3 at; uniform vec3 right; uniform vec2 size; uniform float mirror; out vec2 u; out vec3 w; out float dist;
void main(){ vec3 p = at+right*corner.x*size.x+vec3(0, corner.y*size.y, 0); if(mirror > .5) p.y = 2.*water-p.y; w = p; u = corner*.5+.5; vec4 c = vp*vec4(p,1.); dist = c.w; gl_Position = c; }
