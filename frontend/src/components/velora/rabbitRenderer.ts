import geometry from '@/assets/velora/figure.json'
import lightingUrl from '@/assets/velora/lighting.bin?url'

export type DrawRabbit = (
  x: number,
  y: number,
  drag: number,
  tilt: number,
  bounce: number,
  wave: number,
  spring: number,
) => void
export async function createRenderer(canvas: HTMLCanvasElement, signal: AbortSignal) {
  const response = await fetch(lightingUrl, { signal })
  if (!response.ok) return null
  const occlusion = new Uint8Array(await response.arrayBuffer())
  if (signal.aborted) return null

  const context = canvas.getContext('webgl2', {
    alpha: true,
    antialias: true,
    depth: true,
    powerPreference: 'low-power',
    preserveDrawingBuffer: true,
  })
  if (!context) return null
  const gl = context
  signal.addEventListener('abort', () => gl.getExtension('WEBGL_lose_context')?.loseContext(), {
    once: true,
  })
  const program = gl.createProgram()!
  function shader(type: number, src: string) {
    const sh = gl.createShader(type)!
    gl.shaderSource(sh, src)
    gl.compileShader(sh)
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS))
      throw Error(gl.getShaderInfoLog(sh) || 'Shader error')
    gl.attachShader(program, sh)
    gl.deleteShader(sh)
  }
  shader(
    gl.VERTEX_SHADER,
    `#version 300 es
 precision highp float;
 layout(location=0) in vec3 p;layout(location=1) in vec3 n;layout(location=2) in vec2 opt;
 uniform mat4 model;out vec3 N;flat out int mat;out float ao;
 void main(){vec3 v=(model*vec4(p,1.)).xyz;
 gl_Position=vec4((v.x-452.)/510.,(454.-v.y)/590.,-v.z/920.,1.);
 N=mat3(model)*n;mat=int(opt.x);ao=opt.y;}`,
  )
  const colors = (list: string) =>
    list
      .split(' ')
      .map(
        (c) =>
          'vec3(' +
          c
            .match(/../g)!
            .map((x) => parseInt(x, 16) + '.')
            .join(',') +
          ')',
      )
      .join(',')
  shader(
    gl.FRAGMENT_SHADER,
    `#version 300 es
 precision highp float;
 in vec3 N; flat in int mat;in float ao;out vec4 frag;
 const vec3 lo[12]=vec3[12](${colors('000000 080711 6a3ea8 362650 05031d 587b01 a587bc 3e1c7c fe620a 050516 961352 090626')});
 const vec3 hi[12]=vec3[12](${colors('000000 3d3e4e ccb8ff c7c6fb 231650 e3ff18 fffcff 9856ff ffff4d 5c5c76 ff85bd 413052')});
 float sat(float t){return clamp(t,0.,1.);} float g(float t){return exp(-t*t);}
 float spec(vec3 n,vec3 l,float power){return pow(sat(dot(n,normalize(l))),power);}
 void main(){vec3 n=normalize(N);float x=n.x,y=n.y,z=sat(n.z);vec3 c;
 float X=2.*x*z,Y=2.*y*z;
 if(mat==4){
 c=mix(vec3(8,6,23),vec3(91,49,157),sat(.28-Y*1.2-.24*X));c=mix(c,vec3(151,123,255),g((Y+.52-X*.22)/.3)*.48);
 c=mix(c,vec3(33,15,65),sat((Y-.06)*3.));c=mix(c,vec3(33,243,213),g((Y-.8+X*.3)/.28)*.43);c=mix(c,vec3(249,102,241),g((Y-.65+X*.24)/.19)*.55);
 float t=X+Y*.67;c=mix(c,vec3(212,232,255),sat((-t-.25)*20.)*sat((.47+t)*20.)*sat(.23-Y*1.75)*.41);c=mix(c,vec3(202,220,255),sat((-t-.50)*20.)*sat((.59+t)*20.)*sat(.3-Y)*.5);
 c=mix(c,vec3(236,225,255),g((y+.31)/.025)*sat(1.-X)*.55);c=mix(c,vec3(24,7,42),sat((1.-z)*1.7));c=mix(c,vec3(229,209,255),g((z-.59)/.052)*.72);
 }else if(mat==3){float f=Y+.07*sin(6.*X);
 c=mix(vec3(50,41,75),vec3(232,232,250),.5+.5*sin(10.*f-2.*X));c=mix(c,vec3(253,255,250),sat((-f-.36)*3.6));c=mix(c,vec3(38,29,50),sat((f-.22)*20.)*sat((.48-f)*20.));c=mix(c,vec3(236,255,111),g((f-.62)/.22)*.71);c=mix(c,vec3(250,250,255),g((X+.37)/.13));c=mix(c,vec3(25,19,43),g((X-.56)/.11));c*=.55+.45*ao;
 }else{
 float f1=sat(-.49*x-.67*y+.54*z),f2=sat(.72*x-.52*y+.34*z);
 c=mix(lo[mat],hi[mat],sat(.26+.65*f1+.26*f2+.07*z));c+=vec3(16,13,23)*((.75+.25*x)*sat(y*.9-z*.14));
 float shine=.53*spec(n,vec3(-.42,-.58,.7),13.)+.19*spec(n,vec3(.6,-.48,.63),12.)+.33*spec(n,vec3(.82,.19,.52),26.)+.35*spec(n,vec3(-.79,.44,.45),30.)+.54*spec(n,vec3(-.24,-.61,.75),125.);
 c+=vec3(49,52,62)*shine;c=mix(c,vec3(255),pow(1.-z,3.)*(.62-.3*y));c=mix(c,vec3(222,212,255),g((y+.84)/.16)*sat(.5+z)*.51);c*=.32+.68*ao;}
 frag=vec4(c/255.,1.);}`,
  )
  gl.linkProgram(program)
  if (!gl.getProgramParameter(program, gl.LINK_STATUS))
    throw Error(gl.getProgramInfoLog(program) || 'Link error')
  gl.useProgram(program)
  const { sin, cos, PI, abs, sign } = Math,
    sp = (v: number, e: number) => sign(v) * abs(v) ** e
  // Build one indexed mesh, ordered by joint. Each baked AO byte corresponds to one vertex.
  const V = new Float32Array(occlusion.length * 8),
    I = new Uint32Array(occlusion.length * 6),
    ranges: [number, number][] = []
  let v = 0,
    i = 0
  for (const [x, y, z, a, b, c, m, ang, n, tx, ty, k, bone, nu, nv] of geometry) {
    if (!ranges[bone]) ranges[bone] = [i, 0]
    const si = sin((ang * PI) / 180),
      co = cos((ang * PI) / 180)
    for (let h = 0; h <= nv; h++) {
      const phi = (h * PI) / nv - PI / 2,
        r = sp(sin(phi), 2 / k),
        zr = (k * sp(r, k - 1)) / c,
        cp = cos(phi)
      for (let j = 0; j <= nu; j++) {
        const t = (j * 2 * PI) / nu,
          p = sp(cp * cos(t), 2 / n),
          q = sp(cp * sin(t), 2 / n),
          du = (n * sp(p, n - 1) - tx * zr) / a,
          dv = (n * sp(q, n - 1) - ty * zr) / b,
          l = 1 / Math.sqrt(du * du + dv * dv + zr * zr)
        const o = v * 8
        V[o] = x + a * p * co - b * q * si
        V[o + 1] = y + a * p * si + b * q * co
        V[o + 2] = z + c * r + tx * p + ty * q
        V[o + 3] = (du * co - dv * si) * l
        V[o + 4] = (du * si + dv * co) * l
        V[o + 5] = zr * l
        V[o + 6] = m
        V[o + 7] = occlusion[v] / 255
        if (h && j) {
          const f = v - nu - 2
          I[i++] = f
          I[i++] = f + 1
          I[i++] = v
          I[i++] = f
          I[i++] = v
          I[i++] = v - 1
        }
        v++
      }
    }
    ranges[bone][1] = i - ranges[bone][0]
  }
  for (const [target, data] of [
    [gl.ARRAY_BUFFER, V],
    [gl.ELEMENT_ARRAY_BUFFER, I],
  ] as const) {
    const b = gl.createBuffer()
    gl.bindBuffer(target, b)
    gl.bufferData(target, data, gl.STATIC_DRAW)
  }
  for (let j = 0; j < 3; j++) {
    gl.vertexAttribPointer(j, j === 2 ? 2 : 3, gl.FLOAT, false, 32, 12 * j)
    gl.enableVertexAttribArray(j)
  }
  gl.enable(gl.DEPTH_TEST)
  gl.depthFunc(gl.LEQUAL)
  gl.enable(gl.CULL_FACE)
  gl.frontFace(gl.CW)
  gl.viewport(0, 0, canvas.width, canvas.height)
  const model = gl.getUniformLocation(program, 'model')
  const mul = (a: number[], b: number[]) =>
    Array.from({ length: 16 }, (_, i) => {
      const r = i % 4,
        c = i - r
      return a[r] * b[c] + a[r + 4] * b[c + 1] + a[r + 8] * b[c + 2] + a[r + 12] * b[c + 3]
    })
  const shift = (x: number, y: number, z: number) => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1]
  function spin(x: number, y: number, z: number, yaw = 0, pitch = 0, roll = 0) {
    const u = cos(yaw),
      v = sin(yaw),
      s = sin(pitch),
      t = cos(pitch),
      a = cos(roll),
      b = sin(roll)
    return mul(
      shift(x, y, z),
      mul(
        [a, b, 0, 0, -b, a, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
        mul(
          [u, 0, -v, 0, 0, 1, 0, 0, v, 0, u, 0, 0, 0, 0, 1],
          mul([1, 0, 0, 0, 0, t, -s, 0, 0, s, t, 0, 0, 0, 0, 1], shift(-x, -y, -z)),
        ),
      ),
    )
  }
  const draw: DrawRabbit = (x, y, drag, tilt, bounce, wave, spring) => {
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT)
    const torso = mul(
      shift(0, -bounce * 18, 0),
      spin(425, 512, 57, drag + 0.075 * x, 0.08 * y + tilt, bounce * 0.065 + x * 0.022),
    )
    const head = mul(torso, spin(421, 401, 72, 0.185 * x, 0.138 * y, 0.037 * x - 0.089 * wave))
    // Torso, legs, sleeves, ears, head, pendant. Child poses inherit their parent transform.
    const pose = [
      torso,
      mul(torso, spin(373, 683, 28, 0, 0.19 * bounce, 0.26 * bounce)),
      mul(torso, spin(490, 686, 18, 0, -0.25 * bounce, -0.21 * bounce)),
      mul(torso, spin(274, 494, 37, 0.14 * wave, 0.12 * wave, 0.21 * wave + 0.075 * bounce)),
      mul(torso, spin(558, 478, 51, 0, -0.12 * wave, -0.32 * bounce)),
      mul(head, spin(338, 270, 27, 0, 0, 0.062 * x + 0.225 * spring)),
      mul(head, spin(484, 248, 25, 0, 0, 0.042 * x - 0.19 * spring)),
      head,
      mul(head, spin(610, 393, 112, 0, 0, -0.19 * x - 0.42 * spring)),
    ]
    ranges.forEach(([start, count], j) => {
      gl.uniformMatrix4fv(model, false, pose[j])
      gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_INT, 4 * start)
    })
  }
  return draw
}
