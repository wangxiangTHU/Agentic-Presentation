/* Adapter functions run in one offline page per deck. No HTML interpolation. */
const measureCJK = requests => {
  const segmenter = new Intl.Segmenter('zh', {granularity:'word'})
  return requests.map(({text,width,size,font,bold})=>{
    const pt=size*96/72
    const prepared=Pretext.prepareWithSegments(text,(bold?'700 ':'400 ')+pt+'px "'+font+'"')
    const widths=new Set([width])
    const layout=w=>Pretext.layoutWithLines(prepared,w,pt*1.2).lines
    const initial=layout(width)
    if(initial.length<=1) return {width,lines:1,loss:0,old:0}
    const boundaries = new Set([...segmenter.segment(text)].map(s=>s.index))
    const protect=new Set()
    for (const m of text.matchAll(/\d+(?:[.:–—-]\d+)*\s*(?:分钟|小时|人次|万元|%|人|时|场|天|秒|米|元|月|日|周|次|年)/gu)){
      for(let k=m.index+1;k<m.index+m[0].length;k++) protect.add(k)
    }
    const cost=lines=>{
      let pos=0, score=0
      const sizes=lines.map(l=>l.width)
      for(let i=1;i<lines.length;i++){
        pos+=lines[i-1].text.length
        while(text[pos]===' ') pos++
        if(protect.has(pos))score+=10
        if(!boundaries.has(pos))score+=1.7
        if(/^[，。：；！？、）】》」％%]/u.test(lines[i].text))score+=8
        if(/[（《「【]$/u.test(lines[i-1].text))score+=8
        if(/[。？！；，、]$/u.test(lines[i-1].text))score-=.32
      }
      if(sizes.at(-1)<1.8*pt)score+=6
      return score + 1.65*(1-Math.min(...sizes)/Math.max(1,...sizes))
    }
    const old=cost(initial)
    let best={width,lines:initial.length,old,loss:old}
    for(let w=width-2;w>=width*.72;w-=2) {
      const rows=layout(w)
      if(rows.length!==initial.length)continue
      const loss=cost(rows)
      if(loss+.045<best.loss && Math.max(...rows.map(r=>r.width))<w-1)
        best={width:w,lines:rows.length,old,loss}
    }
    return best
  })
}
const smartFocus=async ({width,height})=>{
  const img=window.designImage, w=img.naturalWidth,h=img.naturalHeight
  const {topCrop:c}=await smartcrop.crop(img,{width:Math.round(width*84),height:Math.round(height*84),
    minScale:1,maxScale:1,ruleOfThirds:true,skinWeight:0,detailWeight:.6,saturationWeight:.3})
  const anchor=(offset,span,frame)=>span-frame<3?.5:Math.min(1,Math.max(0,offset/(span-frame)))
  return {x:anchor(c.x,w,c.width),y:anchor(c.y,h,c.height),score:c.score.total}
}
const ecLayout=({kind,values,labels,peak})=>{
  const node=document.createElement('div')
  const plot=echarts.init(node,null,{width:1000,height:500,renderer:'svg'})
  try{
    const pie=kind==='donut', horizontal=kind==='horizontal'||kind==='pair'
    const category={type:'category',data:labels,show:false,inverse:horizontal}
    const qty={type:'value',min:0,max:peak,show:false}
    const series=pie?[{type:'pie',radius:[132,244],center:[250,250],label:{show:false},data:values[0]}]:
      values.map((data,i)=>({type:'bar',data,barGap:'32%',barCategoryGap:kind==='pair'?'43%':'46%',
        ...(kind==='bridge'||kind==='stack'?{stack:'sum'}:{}),silent:true}))
    plot.setOption({animation:false,grid:{top:0,left:0,right:0,bottom:0},
      xAxis:horizontal?qty:category,yAxis:horizontal?category:qty,series})
    return series.map((s,i)=>{
      const data=plot.getModel().getSeriesByIndex(i).getData()
      return s.data.map((_,j)=>{
        const g=data.getItemLayout(j)
        if (pie) return [g.startAngle,g.endAngle,g.r0,g.r]
        const {x,y,width,height}=g
        return [Math.min(x,x+width)/1000,Math.min(y,y+height)/500,Math.abs(width)/1000,Math.abs(height)/500]
      })
    })
  }finally{plot.dispose()}
}
window.studioAPI={measureCJK,smartFocus,ecLayout}
