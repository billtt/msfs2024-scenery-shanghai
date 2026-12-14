const {chromium}=require('../cache/node_modules/playwright-core')
const assert=require("node:assert/strict")
const path=require("node:path")
const url=require("node:url")
async function main(){
  const browser=await chromium.launch({channel:'chrome',headless:true})
  try{
    const page=await browser.newPage({viewport:{width:1420,height:890}})
    const errors=[]
    page.on('pageerror',e=>errors.push(e.message))
    page.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')errors.push(r.url().split('/').at(-1))})
    page.setDefaultTimeout(10000)
    await page.goto(url.pathToFileURL(path.resolve('previews/index.html')).href)
    async function ready(){
      await page.waitForFunction(()=>['right','left'].every(key=>{
        const im=document.getElementById(key)
        return im.hidden||im.complete&&im.naturalWidth===1920
      }))
    }
    await ready()
    assert.equal(await page.locator('#title').textContent(),'名江七星城')
    assert.equal(await page.locator('#left').getAttribute("src"),"ming-uniform.png")
    assert.equal(await page.locator('#right').getAttribute("src"),"ming-night.png")
    await page.waitForFunction(()=>Array.from(document.querySelectorAll('#strip img')).slice(0,10).every(img=>img.complete&&img.naturalWidth===224))
    await page.screenshot({path:"cache/gallery-desktop.png"})
    const frame=await page.locator('#stage').boundingBox()
    await page.mouse.move(frame.x+frame.width*.49,frame.y+frame.height*.5)
    await page.mouse.down()
    await page.mouse.move(frame.x+frame.width*.78,frame.y+frame.height*.5,{steps:5})
    await page.mouse.up()
    assert.ok(Number(await page.locator('#split').inputValue())>72)
    console.log('Slider, uniform / varied night pair OK.')
    const menu=page.locator('#location')
    const size=await menu.locator('option').count()
    assert.equal(size,42)
    for(let i=0;i<size;i++){
      await menu.selectOption(String(i))
      await ready()
      const buttons=await page.locator('#tabs button').all()
      for(const b of buttons){
        await b.click()
        await ready()
      }
      assert.equal(await page.locator('#status').textContent(),'')
    }
    await page.locator('#next').click()
    assert.equal(await menu.inputValue(),"0")
    await page.locator('#prev').click()
    assert.equal(await menu.inputValue(),String(size-1))
    await page.setViewportSize({width:390,height:772})
    await menu.selectOption({label:'徐汇里弄'})
    await ready()
    assert.equal(await page.locator('#left').getAttribute("src"),"lilong-lite-day.png")
    assert.equal(await page.locator('#right').getAttribute("src"),"lilong-day.png")
    await page.screenshot({path:"cache/gallery-mobile.png",fullPage:true})
    assert.equal(await page.evaluate(()=>document.body.scrollWidth>innerWidth),false)
    assert.deepEqual(errors,[])
    console.log('All '+size+' camera positions loaded. Tested day, night, light intensity and density pairs, previous/next, and phone layout.')
  }finally{
    await browser.close()
  }
}
main().catch(e=>{console.error(e);process.exitCode=1})
