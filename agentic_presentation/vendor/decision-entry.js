// Built offline. Canvas geometry in inches. Only library-authored SVG is sampled.
import {scaleLinear,scaleBand,scalePoint} from 'd3-scale'
import {pie,linkHorizontal,linkVertical} from 'd3-shape'
import {createElement,Timer,DoorOpen,ClipboardCheck,Search,ChartNoAxesColumn,UsersRound,FileText,Truck,MousePointerClick,Layers,CalendarDays,ScanLine,Flag,MapPin,Workflow,BookOpen,Database,Lightbulb,Package} from 'lucide'
const icons={Timer,DoorOpen,ClipboardCheck,Search,ChartNoAxesColumn,UsersRound,FileText,Truck,MousePointerClick,Layers,CalendarDays,ScanLine,Flag,MapPin,Workflow,BookOpen,Database,Lightbulb,Package}
function samples(el,n){
 const len=el.getTotalLength()
 return Array.from({length:n+1},(_,i)=>{
    const p=el.getPointAtLength(len*i/n)
    return [p.x,p.y]
 })
}
function path(d){
 const e=document.createElementNS('http://www.w3.org/2000/svg','path')
 e.setAttribute('d',d)
 return e
}
// Turn a line into a closed editable ribbon, with circular end caps.
function stroke(el,r,n=56){
 const pts=samples(el,n), l=pts.length-1
 if(el.getTotalLength()<.05) return Array.from({length:24},(_,i)=>[pts[0][0]+r*Math.cos(i*Math.PI/12),pts[0][1]+r*Math.sin(i*Math.PI/12)])
 const closed=Math.hypot(pts[0][0]-pts[l][0],pts[0][1]-pts[l][1])<.03
 const angle=pts.map((p,i)=>{
   const a=pts[closed&&i===0?l-1:Math.max(0,i-1)],b=pts[closed&&i===l?1:Math.min(l,i+1)]
   return Math.atan2(b[1]-a[1],b[0]-a[0])+Math.PI/2
 })
 const at=(i,k=0)=>[pts[i][0]+r*Math.cos(angle[i]+k),pts[i][1]+r*Math.sin(angle[i]+k)]
 const cap=(i,offset)=>closed?[]:Array.from({length:7},(_,j)=>at(i,offset-(j+1)*Math.PI/8))
 return [...pts.map((_,i)=>at(i)),...cap(l,0),...pts.map((_,i)=>at(l-i,Math.PI)),...cap(0,Math.PI)]
}
window.studioAPI.composeMarks=({op,n,start,end,values,span,lines,vertical,weight,names})=>{
 if(op==='position'){
   const length=scaleLinear().domain([0,Math.max(...values)]).range([0,span])
   const row=scaleBand().domain(Array.from({length:n},(_,i)=>i)).range([start,end]).paddingInner(.16)
   return {size:row.bandwidth(),rows:row.domain().map(i=>row(i)+row.bandwidth()/2),lengths:values.map(v=>length(v))}
 }
 if(op==='points'){
   const xs=scalePoint().domain(Array.from({length:n},(_,i)=>i)).range([start,end])
   return xs.domain().map(i=>xs(i))
 }
 if(op==='pie')return pie().sort(null)(values).map(d=>[d.startAngle,d.endAngle])
 if(op==='branches'){
   const link=vertical?linkVertical():linkHorizontal()
   return lines.map(([source,target])=>stroke(path(link({source,target})),weight/2))
 }
 if(op==='icons'){
   return names.map(name=>{
     const svg=createElement(icons[name])
     document.body.append(svg)
     try{return Array.from(svg.children).flatMap(el=>{
       const segs=el.tagName==='path'?el.getAttribute('d').split(/(?=M)/).map(path):[el]
       return segs.map(s=>stroke(s,.80))
     })}finally{svg.remove()}
   })
 }
 throw Error('Unexpected mark')
}
