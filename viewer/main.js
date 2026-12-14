import * as T from '../cache/node_modules/three/build/three.module.js'
import { OrbitControls } from '../cache/node_modules/three/examples/jsm/controls/OrbitControls.js'

const el = key => document.getElementById(key)
const data = window.SHANGHAI
const {models,ring,count,origin,scale,tints,details,extent,airports}=data.meta
const [west,south,east,north]=extent
const mapW=east-west,mapH=north-south
const groupIDs=['',...Object.keys(data.meta.groups)]
const preset=data.meta.excluded.map(g=>groupIDs.indexOf(g))
let off=new Set(preset),hidden=new Set(),solo=0
const lookup={},stopGroups={},shortcuts={},groupFirst={}
const projectName='SH24 '+data.meta.selection
const locationSet = [
  [121.5134,31.217,-359,390,536], [121.445,31.261,290,222,389],
  [121.444656,31.216014,-94,94,131], [121.50697,31.2631,159,169,292],
  [121.487,31.267,440,312,493], [121.502,31.2368,415,590,780],
  [121.449,31.205,-369,315,444], [121.49,31.25,0,31500,1500]
]
// Index 8 represents a manually selected position.
locationSet.push(null, [121.452186,31.213093,167,240,264,10])
const menu=document.createDocumentFragment()
for(const [section,spots] of details){
  const opt=document.createElement('optgroup')
  opt.label=section
  for(const [key,label,group,cam] of spots){
    const idx=locationSet.length
    locationSet.push(cam)
    opt.append(new Option(label,String(idx)))
    lookup[idx]=key
    shortcuts[key]=idx
    stopGroups[idx]=groupIDs.indexOf(group)
    if(group&&!groupFirst[group])groupFirst[group]=idx
  }
  menu.append(opt)
}
el('location').prepend(menu)
const stops=document.createElement('optgroup')
stops.label='单独调整的建筑'
for(const [label,location] of data.meta.stops){
  stops.append(new Option(label,String(locationSet.length)))
  locationSet.push(location)
}
el('location').append(stops)
const types = {village:'浦东 · 庭院民居',slab_red:'红瓦多层住宅',slab_gray:'灰瓦多层住宅',slab_flat:'平顶板楼',
  tower:'高层板楼',point:'点式高层',stepped:'错落式住宅',garden:'低层小楼',lane:'里弄排屋',
  shop:'街区商铺',office:'办公楼',campus:'学校或公共建筑',podium:'商业裙房',manuf:'厂房',metal:'金属顶厂房',heritage:'历史建筑'}
const sources = ['邻近建筑推断','遥感估高','楼层数推算','地图标注高度','同组住宅楼层推算','建筑资料所载高度','机场周边估高','按资料与外观估算']
const georef=(x,z)=>[(origin[1]-z/scale[1]).toFixed(5),(origin[0]+x/scale[0]).toFixed(5)].join(', ')
const texture=async(key)=>{
  const tex=await new T.TextureLoader().loadAsync('data:image/png;base64,'+data[key])
  tex.colorSpace=T.SRGBColorSpace
  tex.flipY=key==='base'
  tex.anisotropy=4
  return tex
}
async function main(){
  const stage=el('stage')
  const renderer=new T.WebGLRenderer({canvas:stage,antialias:true,alpha:false})
  renderer.setPixelRatio(Math.min(1.6,window.devicePixelRatio||1))
  renderer.shadowMap.enabled=true
  renderer.shadowMap.type=T.PCFSoftShadowMap
  const packed=Uint8Array.from(atob(data.binary),s=>s.charCodeAt(0))
  const stream=new Blob([packed]).stream().pipeThrough(new DecompressionStream('gzip'))
  const [buffer,map,emis,base]=await Promise.all([new Response(stream).arrayBuffer(),texture('albd'),texture('emis'),texture('base')])
  data.binary=data.albd=data.emis=data.base=''
  const sites=new Int32Array(buffer,0,count*6)
  const scene=new T.Scene()
  const camera=new T.PerspectiveCamera(43,1,2,90000)
  const controls=new OrbitControls(camera,stage)
  controls.maxPolarAngle=Math.PI*.495
  controls.minDistance=21
  controls.maxDistance=210000
  controls.screenSpacePanning=false
  controls.mouseButtons={LEFT:T.MOUSE.ROTATE,MIDDLE:T.MOUSE.PAN,RIGHT:T.MOUSE.PAN}
  stage.addEventListener('mousedown',e=>{if(e.button===1)e.preventDefault()})
  stage.addEventListener('auxclick',e=>{if(e.button===1)e.preventDefault()})
  const world=new T.HemisphereLight(0xeaf4ff,0xb5a998,1.74)
  const sun=new T.DirectionalLight(0xffebcf,2.14)
  sun.castShadow=true
  sun.shadow.mapSize.set(2048,2048)
  sun.shadow.normalBias=.32
  sun.shadow.bias=-.00019
  scene.add(sun,sun.target,world)
  const ground=new T.Mesh(new T.PlaneGeometry(mapW,mapH),new T.MeshLambertMaterial({map:base,alphaTest:.48}))
  ground.position.set((west+east)/2,0,-(north+south)/2)
  ground.rotation.x=-Math.PI/2
  ground.receiveShadow=true
  scene.add(ground)
  // The fifteen coefficients are read from the built glTFs. One material
  // per coefficient, shared by all meshes and all LODs carrying that tint.
  const colorCache=new Map()
  const mats=tints.map(rgb=>{
    const k=rgb.join(',')
    if(!colorCache.has(k)){
      const mat=new T.MeshLambertMaterial({map,emissiveMap:emis,emissiveIntensity:0})
      mat.userData.tint=rgb
      colorCache.set(k,mat)
    }
    return colorCache.get(k)
  })
  const capacity=new Uint32Array(models.length)
  const excluded=new Uint8Array(count)
  const groupCount=new Uint32Array(groupIDs.length)
  const tileSize=950
  const cells=new Map()
  let avg=0
  for(let j=0;j<count;j++){
    const i=j*6
    capacity[sites[i+4]]++
    groupCount[sites[i+5]>>4]++
    const [r,g,b]=tints[sites[i+4]]
    avg+=.2126*r+.7152*g+.0722*b
    const k=Math.floor(sites[i]/100/tileSize)+1000*Math.floor(-sites[i+1]/100/tileSize)
    if(!cells.has(k))cells.set(k,[])
    cells.get(k).push(i)
  }
  avg/=count
  let enabled=0
  function refreshMask(){
    enabled=0
    const disabled=Array.from(groupIDs,(_,j)=>off.has(j))
    for(let i=0;i<count;i++){
      const flags=sites[i*6+5]
      const n=flags>>4
      const skip=lite&&!(flags&8)||hidden.has(i+1)
      const omit=disabled[n]
      if(!skip&&!omit)enabled++
      excluded[i]=Number(skip||omit&&n!==solo)
    }
    el('count').textContent=(lite?'轻量版  ':'完整版  ')+enabled.toLocaleString('zh-CN')+' 处'
    el('selectionSummary').textContent='关闭 '+off.size+' 组 · 隐藏 '+hidden.size+' 栋'
    el('manage').textContent='兼容 · '+(hidden.size===0&&preset.length===off.size&&preset.every(n=>off.has(n))?'SamScene':(!hidden.size&&!off.size?'全开':'自选'))
  }
  let uniform=false
  function relight(){
    const gain=Number(el('gain').value)
    for(const mat of colorCache.values()){
      const rgb=uniform?[avg,avg,avg]:mat.userData.tint
      mat.emissive.setRGB(...rgb)
      mat.emissiveIntensity=night?2.7*Math.min(gain/100,1/Math.max(...rgb)):0
    }
    el('lightbox').hidden=!night
    el('uniform').setAttribute('aria-pressed',String(uniform))
    el('varied').setAttribute('aria-pressed',String(!uniform))
    el('level').textContent=gain+'%'
    el('exportGain').textContent='导出夜灯强度 '+gain+'%'
    el('defaultGain').disabled=gain===100
    schedule()
  }
  el('gain').oninput=relight
  el('defaultGain').onclick=()=>{el('gain').value=100;relight()}
  el('varied').onclick=()=>{uniform=false;relight()}
  el('uniform').onclick=()=>{uniform=true;relight()}
  let offset=sites.byteLength
  const geometry=[]
  const groups=[]
  const factor=[.01,.01,.01,.0001,.0001,.0001,1/30000,1/30000]
  for(let id=0;id<models.length;id++){
    for(let lod=0;lod<3;lod++){
      const [nv,ni]=new Uint16Array(buffer,offset,2)
      offset+=4
      const vertex=new Int16Array(buffer,offset,nv*8)
      offset+=vertex.byteLength
      const tri=new Uint16Array(buffer,offset,ni)
      offset+=tri.byteLength
      const g=new T.BufferGeometry()
      const v=new T.InterleavedBuffer(Float32Array.from(vertex,(val,index)=>val*factor[index%8]),8)
      g.setAttribute('position',new T.InterleavedBufferAttribute(v,3,0))
      g.setAttribute('normal',new T.InterleavedBufferAttribute(v,3,3))
      g.setAttribute('uv',new T.InterleavedBufferAttribute(v,2,6))
      g.setIndex(new T.BufferAttribute(tri,1))
      g.computeBoundingSphere()
      geometry.push(g)
      groups.push(null)
    }
  }
  if(offset!==buffer.byteLength)throw new Error("数据长度不匹配")
  function makeGroup(i){
    const id=Math.floor(i/3)
    const inst=new T.InstancedMesh(geometry[i],mats[id],capacity[id])
    inst.count=0
    inst.frustumCulled=false
    inst.receiveShadow=true
    inst.castShadow=true
    inst.instanceMatrix.setUsage(T.DynamicDrawUsage)
    inst.userData.rows=new Uint32Array(capacity[id])
    scene.add(inst)
    groups[i]=inst
    return inst
  }
  const obj=new T.Object3D()
  const sizes=models.map(m=>Math.hypot(m[2],m[3],m[4]))
  const mini=el('mini'),ctx=mini.getContext('2d')
  const small=document.createElement('canvas')
  small.width=mini.width;small.height=mini.height
  const sg=small.getContext('2d')
  const project=(x,z)=>[(x-west)/mapW*mini.width,(z+north)/mapH*mini.height]
  function overview(){
    sg.fillStyle='#12242c'
    sg.fillRect(0,0,mini.width,mini.height)
    sg.drawImage(base.image,0,0,mini.width,mini.height)
    sg.fillStyle='rgba(0,19,24,.7)'
    sg.fillRect(0,0,mini.width,mini.height)
    sg.fillStyle='rgba(173,223,210,.33)'
    for(let j=0;j<sites.length;j+=6){
      if(excluded[j/6])continue
      const [x,z]=project(sites[j]/100,-sites[j+1]/100)
      sg.fillRect(x,z,1.16,1.16)
    }
    function drawRing(pts,color,width,close=true){
      sg.strokeStyle=color
      sg.lineWidth=width
      sg.beginPath()
      for(const [x,n] of pts)sg.lineTo(...project(x,-n))
      if(close)sg.closePath()
      sg.stroke()
    }
    drawRing(ring,'#f2d69b',2.7)
    for(const [code,air] of Object.entries(airports)){
      drawRing(air.zone,'#80d5e1',2.4)
      for(const ends of air.ends)drawRing(ends,'#f1ffff',2,false)
      const [x,y]=code==='ZSSS'?[-15000,-17600]:[27800,-22000]
      sg.font='bold 23px system-ui';sg.fillStyle='#bbeff3';sg.textAlign='center'
      sg.fillText(code,...project(x,-y))
    }
    sg.fillStyle='#ffe4ad'
    sg.fillText('S20',...project(2500,17900))
  }
  let lite=false,night=false,scheduled=false,chosen=0,custom=null
  let eye=controls.target
  let active=[]
  const regions=el('regions'),limits=el('limits'),lines=limits.getContext('2d')
  const labels=[
    [el('zsss'),-15710,-6740,'hongqiao'],
    [el('s20'),390,480,'ming'],
    [el('zspd'),29860,-11100,'east']
  ]
  for(const [button,,,key] of labels)button.onclick=()=>setloc(shortcuts[key])
  const flat=new T.Vector3()
  function mapPixel(x,y){
    flat.set(x,0,-y).project(camera)
    return [(flat.x+1)*innerWidth/2,(1-flat.y)*innerHeight/2]
  }
  function regionMap(){
    const pixel=renderer.getPixelRatio()
    if(limits.width!==stage.width||limits.height!==stage.height){
      limits.width=stage.width;limits.height=stage.height
    }
    lines.setTransform(pixel,0,0,pixel,0,0)
    lines.clearRect(0,0,innerWidth,innerHeight)
    function trace(points,ink,width,close=true){
      lines.strokeStyle=ink
      lines.lineWidth=width
      lines.lineJoin='round'
      lines.beginPath()
      for(const p of points)lines.lineTo(...mapPixel(...p))
      if(close)lines.closePath()
      lines.stroke()
    }
    trace(ring,'#f1d19d',1.75)
    for(const air of Object.values(airports)){
      trace(air.zone,'#83c5d8',1.7)
      for(const ends of air.ends)trace(ends,'#f6ffff',1.4,false)
    }
    for(const [node,x,y] of labels){
      const [px,py]=mapPixel(x,y)
      node.style.left=px+'px'
      node.style.top=py+'px'
    }
  }
  function display(){
    scheduled=false
    for(const inst of active){
      inst.visible=false
      inst.count=0
    }
    active=[]
    const range=camera.position.distanceTo(eye)
    const large=range>27000&&camera.position.y>range*.82
    regions.hidden=!large
    mini.parentElement.hidden=large
    el('lightbox').hidden=!night||large
    scene.background.set(large?0x10232d:night?0x0b1629:0xbcc7cf)
    stage.dataset.distance=range.toFixed(2)
    const radius=Math.min(77000,Math.max(range*4.2,1950))
    camera.near=Math.max(.27,range*.0022)
    camera.far=range+radius*1.15
    camera.updateProjectionMatrix()
    scene.fog=new T.Fog(scene.background,range+radius*.18,range+radius*.92)
    sun.castShadow=range<3800&&!night
    sun.position.set(eye.x-640,900,eye.z+513)
    sun.target.position.set(eye.x,0,eye.z)
    const width=Math.min(1950,Math.max(range*.9,160))
    const sc=sun.shadow.camera
    sc.left=sc.bottom=-width
    sc.right=sc.top=width
    sc.near=1
    sc.far=5200
    sc.updateProjectionMatrix()
    camera.updateMatrixWorld()
    if(large)regionMap()
    const frustum=new T.Frustum().setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse))
    const sphere=new T.Sphere()
    for(const [k,rows] of cells){
      const kY=Math.round(k/1000),kX=k-kY*1000
      if(Math.abs((kX+.5)*tileSize-eye.x)>radius+tileSize/2||Math.abs((kY+.5)*tileSize-eye.z)>radius+tileSize/2)continue
      for(const j of rows){
      if(excluded[j/6])continue
      const x=sites[j]/100,z=-sites[j+1]/100
      if((x-eye.x)**2+(z-eye.z)**2>radius*radius)continue
      const id=sites[j+4],s=sites[j+3]/12000
      const dist2=(x-camera.position.x)**2+(z-camera.position.z)**2+(camera.position.y-models[id][4]*.5*s)**2
      sphere.center.set(x,models[id][4]*s*.5,z)
      sphere.radius=sizes[id]*s*.68+(sun.castShadow?85:0)
      if(!frustum.intersectsSphere(sphere))continue
      const ratio=sizes[id]*s/Math.sqrt(dist2)
      const slot=id*3+(ratio>=.13?0:ratio>=.027?1:2)
      const inst=groups[slot]||makeGroup(slot)
      if(!inst.count){active.push(inst);inst.visible=true}
      obj.position.set(x,0,z)
      obj.rotation.y=sites[j+2]/20000
      obj.scale.setScalar(s)
      obj.updateMatrix()
      inst.userData.rows[inst.count]=j
      inst.setMatrixAt(inst.count++,obj.matrix)
      }
    }
    for(const inst of active){
      inst.instanceMatrix.clearUpdateRanges()
      inst.instanceMatrix.addUpdateRange(0,inst.count*16)
      inst.instanceMatrix.needsUpdate=true
      inst.boundingSphere=null
    }
    renderer.render(scene,camera)
    el('coords').textContent=georef(eye.x,eye.z)

    ctx.drawImage(small,0,0)
    const [a,b]=project(eye.x,eye.z)
    ctx.beginPath()
    ctx.arc(a,b,10,0,Math.PI*2)
    ctx.fillStyle='#ff874b'
    ctx.strokeStyle='#fff'
    ctx.lineWidth=3
    ctx.fill()
    ctx.stroke()
  }
  function schedule(){if(!scheduled){scheduled=true;requestAnimationFrame(display)}}

  const marker=new T.Mesh(geometry[0],new T.MeshBasicMaterial({
    color:0x6deed2,transparent:true,opacity:.24,depthWrite:false,polygonOffset:true,
    polygonOffsetFactor:-1,polygonOffsetUnits:-1
  }))
  marker.visible=false
  marker.matrixAutoUpdate=false
  scene.add(marker)
  function closeCard(){
    marker.visible=false
    el('card').hidden=true
    el('picked').textContent=''
    schedule()
  }
  function updateSelection(){
    refreshMask()
    overview()
    schedule()
  }
  function applySelection(){
    solo=0
    closeCard()
    updateSelection()
    syncDialog()
  }
  function showPreview(){
    if(!solo)return
    el('card').hidden=false
    el('picked').textContent=data.meta.groups[groupIDs[solo]]+'\n临时预览 · 当前设置已避让这组'
    el('hideSite').textContent='启用这组'
    el('hideSite').onclick=()=>{off.delete(solo);applySelection()}
  }
  el('dismiss').onclick=()=>{if(solo)applySelection();else closeCard()}
  function jump(x,z,dx=-359,y=390,dz=536,targetY=0){
    eye.set(x,targetY,z)
    camera.position.set(x+dx,y,z+dz)
    controls.update()
    closeCard()
    el('notice').textContent=''
    schedule()
  }
  function setloc(j){
    chosen=j
    if(j!==8)el('position').value=''
    el('location').value=String(j)
    let before=solo
    solo=off.has(stopGroups[j])?stopGroups[j]:0
    if(solo!==before)updateSelection()
    if(j===8&&custom){jump(...custom);return}
    if(j===7){
      const f=Math.tan(camera.fov*Math.PI/360)
      const height=Math.min(207000,Math.max(28000/f,33500/camera.aspect/f))
      jump((west+east)/2,-(north+south)/2,0,height,350)
      return
    }
    const [lon,lat,...offset]=locationSet[j]
    if(['sign','ascott-back'].includes(lookup[j]))setMode(true,lite)
    if(['raffles','centre','aia','bund-sky'].includes(lookup[j])){
      offset[0]*=1.27;offset[2]*=1.27
      offset[3]+=19
    }
    if(camera.aspect<1.06){
      const k=Math.min(2.3,1.06/camera.aspect)
      offset[0]*=k
      offset[2]*=k
      offset[1]=(offset[1]-(offset[3]||0))*k+(offset[3]||0)
    }
    jump((lon-origin[0])*scale[0],-(lat-origin[1])*scale[1],...offset)
    showPreview()
  }
  function setMode(n,l){
    night=n
    const changed=lite!==l
    lite=l
    for(const [id,state] of Object.entries({day:!night,night,full:!lite,lite}))el(id).setAttribute('aria-pressed',String(state))
    relight()
    world.color.set(night?0x849ac5:0xe9f2ff)
    world.intensity=night?.23:1.72
    sun.intensity=night?.034:2.22
    scene.background=new T.Color(night?0x0b1629:0xbcc7cf)
    if(changed)closeCard()
    updateSelection()
    if(solo)showPreview()
  }
  function resize(){
    renderer.setSize(innerWidth,innerHeight,false)
    camera.aspect=innerWidth/innerHeight
    camera.fov=camera.aspect<.9?52:43
    camera.updateProjectionMatrix()
    document.documentElement.style.setProperty('--bottom',Math.ceil(document.querySelector('header').getBoundingClientRect().bottom)+'px')
    if(chosen===7)setloc(7)
    schedule()
  }
  function locationOf(j){return georef(sites[j]/100,-sites[j+1]/100)}
  function nickname(j){const [type,label]=models[sites[j+4]];return label||types[type]||'建筑'}
  function describeLight(id){
    const [r,g,b]=tints[id]
    const tone=r>b*1.25?'偏暖':b>r*1.13?'偏冷':'中性'
    const lum=.2126*r+.7152*g+.0722*b
    return tone+' · 楼栋系数 '+lum.toFixed(2)
  }
  function pick(hit){
    const j=hit.object.userData.rows[hit.instanceId]
    const id=sites[j+4],factor=sites[j+3]/12000,slot=j/6+1
    const group=sites[j+5]>>4
    const rows=group&&groupCount[group]>1?' · 同组 '+groupCount[group]+' 处':''
    if(solo&&group!==solo){solo=0;updateSelection()}
    el('picked').textContent=nickname(j)+rows+'\n约 '+Math.round(models[id][4]*factor)+' m · '+sources[sites[j+5]&7]+'\n'+locationOf(j)+'\n'+
      (solo?'临时预览 · 已避让':describeLight(id))
    el('card').hidden=false
    marker.geometry=hit.object.geometry
    hit.object.getMatrixAt(hit.instanceId,marker.matrix)
    marker.matrixWorldNeedsUpdate=true
    marker.visible=true
    el('hideSite').textContent=group?(off.has(group)?'启用这组':'避让这组'):'隐藏此楼'
    el('hideSite').onclick=()=>{
      if(group){if(off.has(group))off.delete(group);else off.add(group)}
      else hidden.add(slot)
      applySelection()
    }
    schedule()
  }
  let down
  stage.addEventListener('pointerdown',e=>{down=e.isPrimary&&e.button===0?[e.clientX,e.clientY]:null})
  stage.addEventListener('pointercancel',()=>{down=null})
  stage.addEventListener('pointerup',e=>{
    if(!down||e.button!==0||Math.hypot(e.clientX-down[0],e.clientY-down[1])>4)return
    down=null
    if(scheduled)display()
    const ray=new T.Raycaster()
    ray.setFromCamera(new T.Vector2(e.clientX/innerWidth*2-1,1-e.clientY/innerHeight*2),camera)
    closeCard()
    if(camera.position.distanceTo(eye)>4800){
      const pos=ray.ray.intersectPlane(new T.Plane(new T.Vector3(0,1,0)),new T.Vector3())
      if(pos)selectPoint(pos.x,pos.z)
      return
    }
    const hit=ray.intersectObjects(active,false)[0]
    if(hit)pick(hit)
    else showPreview()
  })
  function selectPoint(x,z){custom=[x,z];setloc(8)}
  el('location').onchange=e=>setloc(Number(e.target.value))
  el('reset').onclick=()=>setloc(chosen)
  el('full').onclick=()=>setMode(night,false)
  el('lite').onclick=()=>setMode(night,true)
  el('day').onclick=()=>setMode(false,lite)
  el('night').onclick=()=>setMode(true,lite)
  el('about').onclick=()=>el('help').showModal()
  el('jump').onsubmit=e=>{
    e.preventDefault()
    const vals=el('position').value.trim().split(/[,，\s]+/).map(Number)
    const [lat,lon]=vals
    const x=(lon-origin[0])*scale[0],z=-(lat-origin[1])*scale[1]
    if(vals.length!==2||!Number.isFinite(x+z)||x<west||x>east||-z<south||-z>north){
      el('notice').textContent='请使用外环或机场附近的纬度、经度'
      return
    }
    selectPoint(x,z)
  }
  mini.onclick=e=>{
    const box=mini.getBoundingClientRect()
    selectPoint((e.clientX-box.left)/box.width*mapW+west,(e.clientY-box.top)/box.height*mapH-north)
  }
  const checkboxes=[]
  function item(tag,text='',klass=''){
    const a=document.createElement(tag)
    if(text)a.textContent=text
    if(klass)a.className=klass
    return a
  }
  for(const [section,spots] of details){
    el('groupList').append(item('h3',section))
    for(const [, ,group] of spots){
      const n=groupIDs.indexOf(group)
      if(!group||checkboxes[n])continue
      const row=item('div','','row')
      const label=item('label'),checked=item('input')
      checked.type='checkbox'
      checked.dataset.group=group
      checked.onchange=()=>{
        if(checked.checked)off.delete(n)
        else off.add(n)
        applySelection()
      }
      label.append(checked,item('span',data.meta.groups[group]))
      const go=item('button','看楼')
      go.setAttribute('aria-label','看楼 · '+data.meta.groups[group])
      go.onclick=()=>{el('settings').close();setloc(groupFirst[group])}
      row.append(label,go)
      el('groupList').append(row)
      checkboxes[n]=checked
    }
  }
  function syncDialog(){
    checkboxes.forEach((x,n)=>x.checked=!off.has(n))
    el('hiddenList').replaceChildren()
    el('restoreRows').disabled=!hidden.size
    if(!hidden.size)el('hiddenList').append(item('small','暂无。点选街区中的普通楼，选“隐藏此楼”即可加入。'))
    const frag=document.createDocumentFragment()
    for(const slot of hidden){
      const j=(slot-1)*6
      const r=item('div','','row')
      const restore=item('button','恢复')
      restore.onclick=()=>{hidden.delete(slot);applySelection()}
      r.append(item('span',nickname(j)+' · '+locationOf(j)+((lite&&!(sites[j+5]&8))?' · 轻量版未收录':'')),restore)
      frag.append(r)
    }
    el('hiddenList').append(frag)
    el('fileNotice').textContent=''
  }
  el('manage').onclick=()=>{syncDialog();el('settings').showModal()}
  el('closeSettings').onclick=()=>el('settings').close()
  el('sam').onclick=()=>{off=new Set(preset);applySelection()}
  el('allGroups').onclick=()=>{off.clear();applySelection()}
  el('restoreRows').onclick=()=>{hidden.clear();applySelection()}
  el('export').onclick=()=>{
    const gain=Number(el('gain').value)
    const txt=[projectName,...[...off].sort((a,b)=>a-b).map(n=>'off '+groupIDs[n]),...[...hidden].sort((a,b)=>a-b).map(n=>'hide '+n),...(gain===100?[]:['gain '+gain])].join('\r\n')+'\r\n'
    const url=URL.createObjectURL(new Blob([txt],{type:'text/plain;charset=utf-8'}))
    const link=item('a')
    link.download='Selection.txt'
    link.href=url
    document.body.append(link)
    link.click()
    link.remove()
    setTimeout(()=>URL.revokeObjectURL(url),30000)
    el('fileNotice').textContent='已请求下载。将文件命名为 Selection.txt，放在 Build.cmd 旁。'
  }
  el('loadConfig').onclick=()=>el('file').click()
  el('file').onchange=async e=>{
    const f=e.target.files[0]
    if(!f)return
    try{
      if(f.size>5*1024*1024)throw new Error('文件过大，请选用预览器导出的设置文件。')
      const lines=(await f.text()).split(/\r?\n/).map(s=>s.trim()).filter(s=>s&&!s.startsWith('#'))
      if(lines.shift()!==projectName)throw new Error('设置文件与此版地景不匹配，原设置已保留。')
      const groups=new Set(),rows=new Set()
      let gain=null
      for(const line of lines){
        let m=line.match(/^off ([a-z0-9_]+)$/)
        if(m&&groupIDs.indexOf(m[1])>0){groups.add(groupIDs.indexOf(m[1]));continue}
        m=line.match(/^hide ([1-9][0-9]{0,7})$/)
        if(m){
          const n=Number(m[1])
          if(n<=count&&!(sites[(n-1)*6+5]>>4)){rows.add(n);continue}
        }
        m=line.match(/^gain ([1-9][0-9]{1,2})$/)
        if(m&&gain===null&&Number(m[1])>=35&&Number(m[1])<=190){
          gain=Number(m[1]);continue
        }
        throw new Error('有无法识别的设置，原设置已保留。')
      }
      off=groups
      hidden=rows
      el('gain').value=gain??100
      uniform=false
      relight()
      applySelection()
      el('fileNotice').textContent='已导入 '+f.name
    }catch(err){el('fileNotice').textContent=err.message}
    finally{el('file').value=''}
  }
  controls.addEventListener('change',schedule)
  window.addEventListener('resize',resize)
  setMode(true,false)
  resize()
  setloc(shortcuts[location.hash.slice(1)]??shortcuts.ming)
  el('loading').hidden=true
}
main().catch(e=>{
  console.error(e)
  el('loading').textContent='无法载入三维预览。请用支持 WebGL 2 的新版浏览器打开。'+e.message
})
