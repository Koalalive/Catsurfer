// Both interactive pages use the same camera and display-only geometry.
function createViewer(canvas) {
  const gl = canvas.getContext('webgl', {antialias:true})
  if (!gl) return null
  const program = gl.createProgram()
  function compile(type,source) {
    const shader = gl.createShader(type)
    gl.shaderSource(shader,source)
    gl.compileShader(shader)
    if (!gl.getShaderParameter(shader,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(shader))
    gl.attachShader(program,shader)
    gl.deleteShader(shader)
  }
  compile(gl.VERTEX_SHADER, `
    attribute vec3 point;
    attribute vec4 light;
    uniform mat3 rotation;
    uniform vec2 scale;
    varying vec3 normal;
    varying float visibility;
    void main() {
      vec3 p = rotation * point;
      normal = rotation * light.xyz;
      visibility = light.w;
      gl_Position = vec4(p.xy * scale, -p.z * 0.5, 1.0);
    }`)
  compile(gl.FRAGMENT_SHADER, `
    precision mediump float;
    varying vec3 normal;
    varying float visibility;
    void main() {
      vec3 n = normalize(normal);
      float diffuse = max(0.0, dot(n,normalize(vec3(-0.6,0.8,0.65))));
      float fill = max(0.0, dot(n,normalize(vec3(0.75,0.22,0.5))));
      float rim = max(0.0, dot(n,normalize(vec3(0.6,0.72,-0.38))));
      float gloss = pow(max(0.0,dot(n,normalize(vec3(-0.34,0.44,0.91)))),26.0);
      float v = clamp(visibility,0.0,1.0);
      vec3 base = mix(vec3(0.57,0.20,0.15),vec3(0.99,0.58,0.44),v);
      vec3 body = base * (0.21 + 0.77*diffuse + 0.27*fill) * (0.24 + 0.76*v);
      vec3 sheen = 0.28*gloss*vec3(1.0,0.95,0.93) + 0.57*rim*rim*vec3(0.76,0.88,1.0);
      gl_FragColor = vec4(sqrt(body+v*sheen),1.0);
    }`)
  gl.linkProgram(program)
  if (!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program))
  gl.useProgram(program)
  gl.enable(gl.DEPTH_TEST)
  const point = gl.getAttribLocation(program,'point')
  const light = gl.getAttribLocation(program,'light')
  gl.enableVertexAttribArray(point)
  gl.enableVertexAttribArray(light)
  const rotation = gl.getUniformLocation(program,'rotation')
  const scale = gl.getUniformLocation(program,'scale')
  let yaw, pitch, zoom, pending = false, split = 0.5
  const models = []
  function basis() {
    const a = Math.cos(yaw), b = Math.sin(yaw)
    const c = Math.cos(pitch), d = Math.sin(pitch)
    return [-b,-a*d,a*c, a,-b*d,b*c, 0,c,d]
  }
  function draw() {
    pending = false
    if (canvas.hidden || !models.length) return
    const density = Math.min(devicePixelRatio,2)
    const w = Math.round(canvas.clientWidth*density)
    const h = Math.round(canvas.clientHeight*density)
    if (!w || !h) return
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w
      canvas.height = h
    }
    gl.viewport(0,0,w,h)
    gl.uniformMatrix3fv(rotation,false,basis())
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT)
    // Clip only the fragments, preserving a single projection across the cut.
    const cut = Math.round(w*split)
    if (models.length === 2) gl.enable(gl.SCISSOR_TEST)
    models.forEach(({vertices,faces,fit,count},i)=>{
      if (models.length === 2) gl.scissor(i ? cut : 0,0,i ? w-cut : cut,h)
      gl.bindBuffer(gl.ARRAY_BUFFER,vertices)
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,faces)
      gl.vertexAttribPointer(point,3,gl.SHORT,true,10,0)
      gl.vertexAttribPointer(light,4,gl.BYTE,true,10,6)
      gl.uniform2f(scale,zoom*fit*h/w,zoom*fit)
      gl.drawElements(gl.TRIANGLES,count,gl.UNSIGNED_SHORT,0)
    })
    if (models.length === 2) gl.disable(gl.SCISSOR_TEST)
  }
  function redraw() {
    zoom = Math.min(4,Math.max(0.4,zoom))
    pitch = Math.max(-Math.PI/2,Math.min(Math.PI/2,pitch))
    if (!pending) requestAnimationFrame(draw)
    pending = true
  }
  function reset() {
    yaw = 2.65
    pitch = 0.77
    zoom = 1
    redraw()
  }
  function upload(mesh,index) {
    const model = models[index] ||= {vertices:gl.createBuffer(),faces:gl.createBuffer()}
    if (model.mesh === mesh) return
    model.mesh = mesh
    const data = Uint8Array.from(atob(mesh.bytes),ch=>ch.charCodeAt(0))
    const offset = mesh.vertices*10
    gl.bindBuffer(gl.ARRAY_BUFFER,model.vertices)
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,model.faces)
    gl.bufferData(gl.ARRAY_BUFFER,data.subarray(0,offset),gl.STATIC_DRAW)
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,data.subarray(offset),gl.STATIC_DRAW)
    model.count = (data.byteLength-offset)/2
    if (mesh.relative_span) {
      model.fit = 0.96*mesh.relative_span
      return
    }
    const points = new Int16Array(data.buffer,0,mesh.vertices*5)
    const axes = basis()
    let extent = 0
    for (let i=0;i<points.length;i+=5) {
      const x = points[i], y = points[i+1], z = points[i+2]
      extent = Math.max(extent,0.72*Math.abs(axes[0]*x+axes[3]*y),
                        Math.abs(axes[1]*x+axes[4]*y+axes[7]*z))
    }
    model.fit = 0.87*32767/extent
  }
  function load(mesh,keepView=false,second=null) {
    if (!keepView || !mesh.relative_span) reset()
    upload(mesh,0)
    if (second) upload(second,1)
    else if (models.length === 2) {
      const old = models.pop()
      gl.deleteBuffer(old.vertices)
      gl.deleteBuffer(old.faces)
    }
    redraw()
  }
  const touches = new Map()
  const distance = () => {
    const [a,b] = touches.values()
    return Math.max(1,Math.hypot(a.clientX-b.clientX,a.clientY-b.clientY))
  }
  canvas.onpointerdown = event => {
    canvas.setPointerCapture(event.pointerId)
    touches.set(event.pointerId,event)
  }
  canvas.onlostpointercapture = event => touches.delete(event.pointerId)
  canvas.onpointermove = event => {
    const last = touches.get(event.pointerId)
    if (!last) return
    const pinch = touches.size === 2 && distance()
    touches.set(event.pointerId,event)
    if (pinch) zoom *= distance()/pinch
    else if (touches.size === 1) {
      const speed = Math.PI/canvas.clientWidth
      yaw -= (event.clientX-last.clientX)*speed
      pitch += (event.clientY-last.clientY)*speed
    }
    redraw()
  }
  canvas.addEventListener('wheel', event=>{
    event.preventDefault()
    zoom *= Math.exp(-Math.sign(event.deltaY)*0.12)
    redraw()
  },{passive:false})
  canvas.onkeydown = event => {
    switch(event.key) {
      case 'ArrowLeft': yaw += 0.15; break
      case 'ArrowRight': yaw -= 0.15; break
      case 'ArrowUp': pitch -= 0.15; break
      case 'ArrowDown': pitch += 0.15; break
      case '+': case '=': zoom *= 1.15; break
      case '-': zoom /= 1.15; break
      case 'Home': reset(); break
      default: return
    }
    event.preventDefault()
    redraw()
  }
  canvas.ondblclick = reset
  new ResizeObserver(redraw).observe(canvas)
  return {load,reset,setSplit(value){ split = value; redraw() }}
}
