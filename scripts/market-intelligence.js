/* Independent, local-only public headline analysis. Not a sales forecast. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.HafeleMarket=api;})(typeof globalThis==='object'?globalThis:this,function(){
'use strict';
const DAY=86400000;
const fold=v=>String(v??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[đĐ]/g,'d').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim().replace(/\s+/g,' ');
const topics=[
 {id:'projects',name:'Dự án xây dựng',test:/\b(du an|khoi cong|dong tho|cat noc|can ho|khu do thi|khach san|benh vien|trung tam thuong mai|construction|real estate)\b/},
 {id:'kitchen',name:'Bếp & thiết bị',test:/\b(tu bep|thiet bi bep|bep tu|may hut mui|may rua bat|kitchen|cabinet|cooktop|dishwasher)\b/},
 {id:'interiors',name:'Nội thất & phụ kiện',test:/\b(noi that|phu kien|khoa cua|ban le|vat lieu xay dung|furniture|hardware|door lock|plywood|wood products)\b/},
 {id:'trade',name:'Xuất khẩu & chính sách',test:/\b(xuat khau|thue quan|phong ve thuong mai|eudr|cbam|tariff|antidumping|anti dumping|export|customs)\b/}
];
const validURL=v=>{try{const u=new URL(v);return ['http:','https:'].includes(u.protocol)&&!u.username&&!u.password?u.href:''}catch{return ''}};
function analyze({items=[],updated,coverage,now=Date.now(),sourcePrivate=false,sourceError=false}={}){
 if(sourcePrivate)return {status:'private',topics:[]};
 const asOf=Date.parse(updated||'');
 if(!Number.isFinite(asOf)||asOf>now+2*3600000||!coverage||!Number.isFinite(coverage.ok)||!Number.isFinite(coverage.total)||coverage.total<=0||coverage.ok<0||coverage.ok>coverage.total)return {status:'unknown',topics:[]};
 const fresh=now-asOf<=8*3600000, full=coverage.ok===coverage.total, capped=items.length>=500||coverage.rawCount>=500;
 const groups=new Map();
 for(const r of items){
  const k=fold(r.title);const stamp=Date.parse(r.firstPublished||r.published||'');
  if(!k||!Number.isFinite(stamp)||stamp>asOf||stamp<=asOf-30*DAY)continue;
  const sources=(r.sources||[]).filter(x=>validURL(x.url)).map(x=>({name:String(x.name||'Nguồn'),url:validURL(x.url)}));
  if(!sources.length)continue;
  const old=groups.get(k);
  if(old){old.stamp=Math.min(old.stamp,stamp);old.sources=[...new Map([...old.sources,...sources].map(s=>[s.url,s])).values()];old.official=old.official||r.official===true;}
  else groups.set(k,{title:r.title,key:k,stamp,sources,official:r.official===true});
 }
 const all=[...groups.values()];
 const freshCompare=fresh&&full&&!capped&&!sourceError;
 return {status:freshCompare?'observed':sourceError?'stale':!fresh?'stale':!full?'partial':'capped',asOf,coverage:{ok:coverage.ok,total:coverage.total},count:all.length,topics:topics.map(t=>{
   const selected=all.filter(r=>t.test.test(r.key)).sort((a,b)=>b.stamp-a.stamp||Number(b.official)-Number(a.official));
   const recent=selected.filter(r=>r.stamp>asOf-7*DAY);
   const previous=selected.filter(r=>r.stamp<=asOf-7*DAY&&r.stamp>asOf-14*DAY);
   return {id:t.id,name:t.name,recent:recent.length,previous:previous.length,total:selected.length,delta:freshCompare?recent.length-previous.length:null,
    evidence:selected.slice(0,3).map(r=>({title:r.title,stamp:r.stamp,sources:r.sources,official:r.official}))}
 })};
}
return {analyze,fold};
});
