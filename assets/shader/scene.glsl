// Shared scene: used for the live wallpaper and for the still image.
// Needs: iTime (seconds), iRes (pixels), hueA / hueB / spark (colours).
float h21(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
float vn(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);
  return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y); }
float fbm(vec2 p){ float a=.5,s=0.; for(int i=0;i<4;i++){ s+=a*vn(p); p=p*2.03+7.1; a*=.5; } return s; }
// Hex cell: xy = position inside the cell, zw = cell id.
vec4 hexc(vec2 p){ vec2 r=vec2(1.,1.7320508),h=r*.5; vec2 a=mod(p,r)-h,b=mod(p-h,r)-h; vec2 g=dot(a,a)<dot(b,b)?a:b; return vec4(g,floor((p-g)*vec2(2.,1.1547005)+.5)); }  // whole-number ids
float hexd(vec2 p){ p=abs(p); return max(dot(p,vec2(.5,.8660254)),p.x); }
vec3 scene(vec2 uv){            // uv: y up, 0..1 ; x scaled by aspect, centred
  float hor=.40+.035*cos(uv.x*1.15);          // gently curved horizon
  float d=uv.y-hor;
  vec3 col=vec3(.012,.018,.045);
  float side=smoothstep(.0,1.,.5+.5*sin(uv.x*1.9+2.6+iTime*.05));
  vec3 tint=mix(hueA,hueB,side);
  if(d>0.){
    col+=tint*.55*exp(-d*13.)+tint*.12*exp(-d*3.5);
    for(int i=0;i<3;i++){                       // light curtains
      float k=float(i);
      float w=uv.x*(1.1+k*.35)+k*2.7+.55*fbm(vec2(uv.x*1.3+k*9.,iTime*.035+k));
      float ridge=pow(1.-abs(2.*fract(w*.42+iTime*.004*(k+1.))-1.),7.);
      float up=smoothstep(.0,.05,d)*exp(-d*(3.6+k));
      float rays=.55+.45*vn(vec2(uv.x*46.+k*31.,iTime*.25));
      col+=mix(hueA,hueB,fract(k*.5+side*.6))*ridge*up*rays*.62;
    }
    vec2 g=uv*90.; float s=h21(floor(g)); vec2 o=fract(g)-.5;
    if(s>.985) col+=vec3(.75,.9,1.)*smoothstep(.09,.0,length(o))*(.35+.65*sin(iTime*.8+s*900.)*.5+.3)*smoothstep(.05,.35,d);
  } else {
    float z=.20/(-d+.004); vec2 p=vec2(uv.x*z*3.4,z*3.6+iTime*.09);
    vec4 c=hexc(p); float e=.5-hexd(c.xy); float px=max(z*z*16./iRes.y,.002)*1.1;
    float id=h21(c.zw*1.37+3.);
    float fog=exp(-z*.16), far=clamp(1.-px*2.4,0.,1.);
    float line=smoothstep(.022+px,.008,e)*far;
    float glow=exp(-e*9.)*.35*far;
    float wave=exp(-pow(fract(length(c.zw*vec2(.5,.48))*.045-iTime*.045)-.5,2.)*90.);
    float lit=smoothstep(.80,1.,.5+.5*sin(iTime*.35+id*260.))*step(.62,id);
    vec3 t=mix(tint,id>.965?spark:tint,.95);
    col+=tint*(line*.42+glow*.22)*fog;
    col+=t*(lit*.42+wave*.26*id)*smoothstep(.0,.09,e)*(.55+.9*smoothstep(.5,.0,e))*fog*mix(.5,1.,far);
    col+=tint*.55*exp(d*19.);                   // horizon light on the tiles
    float refl=exp(-abs(uv.x-.25)*2.2)*exp(d*5.); col+=hueB*.10*refl;
  }
  col+=mix(tint,vec3(1),.65)*exp(-abs(d)*230.)*(.55+.45*exp(-uv.x*uv.x*1.3));
  col*=1.-.34*pow(length((uv-vec2(0.,.5))*vec2(.62,1.)),2.);
  col=1.-exp(-col*1.55);
  return col+(h21(uv*iRes+iTime)-.5)/200.;      // hides banding
}
