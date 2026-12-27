// Sheets of dark glass folding slowly over one another, lit from the upper left. Quiet in the middle, where windows and the clock sit.
// Needs: iTime (seconds), iRes (pixels), hueA / hueB / spark (colours).
float h21(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
float fold(vec2 p,float k,float t){ return .5+.17*sin(p.x*1.25+k*1.9+t*.11)+.07*sin(p.x*2.7-k*2.3-t*.17)+(1.7-k)*.205+p.x*.13*sin(k*1.3+t*.04); }
vec3 scene(vec2 uv){            // uv: y up, 0..1 ; x scaled by aspect, centred
  float t=iTime, side=smoothstep(-1.,1.,uv.x+.35*sin(t*.05));
  vec3 col=mix(vec3(.014,.026,.066),vec3(.034,.028,.092),side)+hueA*.16*exp(-2.3*length(uv-vec2(-.75,1.05)))+hueB*.10*exp(-2.6*length(uv-vec2(.95,.95)));
  for(int i=0;i<5;i++){
    float k=float(i), y=fold(uv,k,t), e=.004, s=(fold(uv+vec2(e,0),k,t)-y)/e;       // edge height and slope
    float d=(y-uv.y)/sqrt(1.+s*s);                                                  // distance below the edge
    if(d>-.02){
      float in_=smoothstep(-.0012,.0012,d), lit=clamp(.55-.75*s,0.,1.);              // edges facing the light catch it
      vec3 tone=mix(hueA,hueB,clamp(side*.8+.12*k-.1,0.,1.));
      vec3 body=mix(vec3(.010,.018,.048),tone*.42,exp(-d*4.6)*(.45+.55*lit));
      col=mix(col,body+col*.28*exp(-d*3.),in_*.93);                                  // each sheet lets some of the one behind through
      col+=in_*tone*.42*exp(-d*20.)*(.30+.70*lit);                                   // glow inside the edge
      col+=mix(tone,vec3(1.),.72)*exp(-abs(d-.0016)*760.)*(.14+.86*lit*lit);         // bright rim
      col+=in_*vec3(.75,.88,1.)*.12*lit*exp(-pow((d-.030)*52.,2.));                  // second reflection
      col+=spark*.045*in_*exp(-d*9.)*smoothstep(.75,1.,sin(uv.x*.9+k*2.1+t*.07));
    }
  }
  col*=1.-.30*pow(length((uv-vec2(0.,.5))*vec2(.62,1.)),2.);
  col=col/(1.+col*.35);
  return col+(h21(uv*iRes.y+fract(t))-.5)/255.;                                      // stops banding in the dark parts
}
