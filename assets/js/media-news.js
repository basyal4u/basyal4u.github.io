(function(){
'use strict';
const cards=Array.from(document.querySelectorAll('.media-card'));
const controls=document.getElementById('mediaControls');
if(!cards.length||!controls)return;
let category='All';
const search=document.getElementById('mediaSearch');
const count=document.getElementById('mediaCount');
const empty=document.getElementById('mediaEmpty');
function update(){
  const q=search.value.trim().toLowerCase();
  let shown=0;
  cards.forEach(card=>{
    const visible=(category==='All'||card.dataset.category===category)&&card.textContent.toLowerCase().includes(q);
    card.hidden=!visible;
    if(visible)shown++;
  });
  count.textContent=String(shown);
  const label=document.getElementById('mediaCountLabel');if(label)label.textContent=shown===1?'story':'stories';
  empty.hidden=shown!==0;
}
controls.querySelectorAll('[data-media-filter]').forEach(btn=>btn.addEventListener('click',()=>{
  category=btn.dataset.mediaFilter;
  controls.querySelectorAll('[data-media-filter]').forEach(x=>{x.setAttribute('aria-pressed',String(x===btn));x.classList.toggle('active',x===btn)});
  update();
}));
search.addEventListener('input',update);
document.querySelectorAll('.media-cover img').forEach(img=>{
  const fallback=()=>{img.hidden=true};
  img.addEventListener('error',fallback,{once:true});
  if(img.complete&&!img.naturalWidth)fallback();
});
controls.hidden=false;
update();
})();
