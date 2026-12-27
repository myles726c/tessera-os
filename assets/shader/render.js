// node render.js OUT.png "r,g,b" "r,g,b" "r,g,b" [time] [w] [h] [scene.glsl|glass.glsl]
const { chromium } = require('playwright'), fs = require('fs'), path = require('path');
const [out, a, b, s, t = 40, w = 3840, h = 2160, scene = 'scene.glsl'] = process.argv.slice(2);
(async () => {
  const br = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const pg = await br.newPage();
  const v = x => `const vec3 ${x[0]}=vec3(${x[1].split(',').map(n => (+n / 255).toFixed(4))});`;
  const fs_ = `#version 300 es\nprecision highp float; out vec4 o; const float iTime=${(+t).toFixed(2)}; const vec2 iRes=vec2(${w}.,${h}.);`
    + v(['hueA', a]) + v(['hueB', b]) + v(['spark', s]) + fs.readFileSync(path.join(__dirname, scene), 'utf8')
    + 'void main(){ vec2 q=gl_FragCoord.xy/iRes; o=vec4(scene(vec2((q.x-.5)*iRes.x/iRes.y,q.y)),1); }';
  const url = await pg.evaluate(([f, w, h]) => {
    const c = Object.assign(document.createElement('canvas'), { width: w, height: h }), g = c.getContext('webgl2', { preserveDrawingBuffer: true });
    const p = g.createProgram();
    for (const [k, src] of [[g.VERTEX_SHADER, '#version 300 es\nvoid main(){ vec2 p=vec2(gl_VertexID%2*4-1,gl_VertexID/2*4-1); gl_Position=vec4(p,0,1); }'], [g.FRAGMENT_SHADER, f]]) {
      const s = g.createShader(k); g.shaderSource(s, src); g.compileShader(s);
      if (!g.getShaderParameter(s, g.COMPILE_STATUS)) throw Error(g.getShaderInfoLog(s)); g.attachShader(p, s);
    }
    g.linkProgram(p); g.useProgram(p); g.enable(g.SCISSOR_TEST);
    for (let y = 0; y < h; y += 270) { g.scissor(0, y, w, 270); g.viewport(0, 0, w, h); g.drawArrays(g.TRIANGLES, 0, 3); g.finish(); }
    return c.toDataURL('image/png');
  }, [fs_, +w, +h]);
  fs.writeFileSync(out, Buffer.from(url.split(',')[1], 'base64')); await br.close();
})().catch(e => { console.error(e.message); process.exit(1); });
