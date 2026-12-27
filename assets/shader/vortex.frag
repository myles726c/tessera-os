#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf { mat4 qt_Matrix; float qt_Opacity; float t; float busy; vec4 tone; };
// A small blue whirlpool: arms winding into a bright eye, under a glass rim.
void main() {
    vec2 p = (qt_TexCoord0 - .5) * 2.; float r = length(p), a = atan(p.y, p.x);
    if (r > 1.) { fragColor = vec4(0.); return; }
    float w = a + 3.4 * log(r + .06);
    float arms = .5 + .5 * sin(w * 3. + t * 1.6), fine = .5 + .5 * sin(w * 7. - r * 6. + t * 2.7), thread = .5 + .5 * sin(w * 13. + r * 9. + t * 3.9);
    float l = pow(arms, 2.2) * .85 + pow(fine, 4.) * .45 + pow(thread, 9.) * .35;
    float body = smoothstep(.97, .55, r), eye = exp(-r * r * mix(34., 15., busy)), hollow = smoothstep(.02, .3, r);
    vec3 deep = vec3(.01, .05, .20), mid = tone.rgb, hot = vec3(.82, .96, 1.);
    vec3 c = mix(deep, mid, clamp(l * hollow * 1.05, 0., 1.)); c = mix(c, hot, pow(clamp(l - .62, 0., 1.), 1.4) * (1. - r) * 1.5);
    c += hot * eye * (1. + .35 * busy * sin(t * 7.)) + mid * .5 * exp(-r * 4.5);
    float rim = smoothstep(.055, 0., abs(r - .93)), light = .30 + .70 * smoothstep(-.3, 1., dot(normalize(p + 1e-4), normalize(vec2(-.6, -.8))));
    float gloss = smoothstep(.55, 0., length((p - vec2(-.22, -.60)) * vec2(.8, 1.9))) * .24;
    float al = max(body * (.74 + .26 * l), rim * .75 * light); c = c * body + vec3(.80, .93, 1.) * rim * light * .85 + gloss;
    al = clamp(al + gloss, 0., 1.) * smoothstep(1., .965, r);
    fragColor = vec4(min(c, vec3(1.)) * al, al) * qt_Opacity;
}
