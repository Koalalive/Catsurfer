// Optional browser regression. Run with Node, Playwright and a local Chrome installation.
const assert = require('node:assert/strict')
const path = require('node:path')
const {pathToFileURL} = require('node:url')
const {chromium} = require('playwright')

async function check(browser,width) {
  const page = await browser.newPage({viewport:{width,height:900},deviceScaleFactor:width<600 ? 2 : 1})
  const errors = []
  page.on('pageerror',e=>errors.push(e.message))
  page.on('request',r=>{ if (!r.url().startsWith('file:')) errors.push(r.url()) })
  page.on('requestfailed',r=>errors.push(r.url()))
  // Read at draw time. A browser may discard the backbuffer at the end of each frame.
  await page.addInitScript(()=>{
    const gl = WebGLRenderingContext.prototype
    const draw = gl.drawElements
    gl.drawElements = function(...args) {
      const result = draw.apply(this,args)
      const w = this.drawingBufferWidth, h = this.drawingBufferHeight
      const rgba = new Uint8Array(w*h*4)
      this.readPixels(0,0,w,h,this.RGBA,this.UNSIGNED_BYTE,rgba)
      window.frame = {w,rgba}
      return result
    }
  })
  const url = pathToFileURL(path.join(__dirname,'../docs/cat-3d.html'))
  await page.goto(url.href)
  const settle = () => page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done()))))
  const canvas = page.locator('canvas')
  const slider = page.getByRole('slider')
  const show = async name => {
    await page.getByRole('button',{name,exact:true}).click()
    await settle()
  }
  await canvas.press('ArrowLeft')
  await canvas.press('+')
  await show('只看左侧')
  await page.evaluate(()=>{ window.before = frame.rgba })
  await show('只看右侧')
  await page.evaluate(()=>{ window.after = frame.rgba })
  await show('左右对照')
  const box = await canvas.boundingBox()
  await page.mouse.move(box.x+box.width/2,box.y+box.height/2)
  await page.mouse.down()
  await page.mouse.move(box.x+box.width*.72,box.y+box.height/2,{steps:6})
  await page.mouse.up()
  await settle()
  const fraction = Number(await slider.inputValue())/100
  assert.ok(Math.abs(fraction-.72)<.02)
  const result = await page.evaluate(fraction=>{
    const cut = Math.round(frame.w*fraction)
    let changes = 0, mismatches = 0
    for (let i=0; i<frame.rgba.length; i++) {
      const reference = Math.floor(i/4)%frame.w<cut ? before : after
      if (before[i]!==after[i]) changes++
      if (reference[i]!==frame.rgba[i]) mismatches++
    }
    return {changes,mismatches,overflow:document.body.scrollWidth>innerWidth}
  },fraction)
  assert.ok(result.changes>1000)
  assert.equal(result.mismatches,0)
  assert.equal(result.overflow,false)
  await show('复位')
  assert.equal(await slider.inputValue(),'50')
  assert.deepEqual(errors,[])
  await page.close()
  console.log('Verified offline 3D split at width',width)
}

async function main() {
  const browser = await chromium.launch({channel:'chrome',headless:true,chromiumSandbox:true})
  try {
    for (const width of [320,390,830,1440]) await check(browser,width)
  } finally {
    await browser.close()
  }
}

main().catch(error=>{console.error(error); process.exitCode=1})
