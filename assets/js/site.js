(function(){
 const page=location.pathname.replace(/\.html$/,'').replace(/\/$/,'')||'/index';
 const isAdmin=page==='/admin'||page.startsWith('/admin/');
 const base=isAdmin?'../':'';
 const nav=`<header class="site-header"><div class="container nav-wrap"><a class="brand" href="${base}index.html">Ganga Prasad <span>Basyal, PhD</span></a><button class="nav-toggle" aria-label="Menu" aria-expanded="false">☰</button><nav class="nav-links"><a class="nav-labs" href="${base}teaching.html#student-access">Labs</a><a href="${base}about.html">About</a><a href="${base}research.html">Research &amp; Publications</a><a href="${base}teaching.html">Teaching</a><a href="${base}professional.html">Professional</a><a href="${base}news.html">News</a><a href="${base}contact.html">Contact</a></nav></div></header>`;
 const foot=`<footer class="site-footer"><div class="container footer-grid"><div><strong>Ganga Prasad Basyal, PhD</strong><div>Assistant Professor of Information Systems · Dakota State University</div></div><div class="small">© ${new Date().getFullYear()} Ganga Prasad Basyal</div></div></footer>`;
 document.querySelectorAll('[data-site-nav]').forEach(x=>x.innerHTML=nav);document.querySelectorAll('[data-site-footer]').forEach(x=>x.innerHTML=foot);
 document.querySelectorAll('.nav-links a').forEach(a=>{const u=new URL(a.href);if(u.pathname.replace(/\.html$/,'')===page&&(!u.hash||u.hash===location.hash))a.setAttribute('aria-current','page')});
 const t=document.querySelector('.nav-toggle'),n=document.querySelector('.nav-links'); if(t&&n)t.onclick=()=>{const open=n.classList.toggle('open');t.setAttribute('aria-expanded',String(open));};
 if(!isAdmin){
   const tutorialHref='neural-network-tutorial.html';
   const teachingCard=document.querySelector('.ai-teaching-lab');
   if(teachingCard && !teachingCard.querySelector('[data-nn-tutorial-link]')){
     const primary=teachingCard.querySelector('a.btn.primary');
     if(primary){const link=document.createElement('a');link.className='btn';link.href=tutorialHref;link.setAttribute('data-nn-tutorial-link','');link.textContent='Chapter 2 · Neural Network Tutorial →';primary.insertAdjacentElement('afterend',link);}
   }
   if(document.body && page.endsWith('/ai-lab')){
     document.body.classList.add('ai-lab-coherent');
     if(!document.querySelector('link[data-ai-lab-coherence]')){const css=document.createElement('link');css.rel='stylesheet';css.href='assets/css/ai-lab-coherence.css?v=20260828e';css.setAttribute('data-ai-lab-coherence','');document.head.appendChild(css);}
     if(!document.querySelector('[data-nn-tutorial-banner]')){
       const hero=document.querySelector('.page-hero');if(hero){const section=document.createElement('section');section.setAttribute('data-nn-tutorial-banner','');section.innerHTML=`<div class="container"><div class="card" style="margin:24px 0;padding:22px;display:flex;gap:22px;align-items:center;justify-content:space-between;flex-wrap:wrap"><div><div class="kicker">BADM-201 · Guided chapter labs</div><h2 style="margin:.25rem 0">From Neural Features to Language Decisions</h2><p style="margin:0;max-width:780px">Operate Chapter 2 CNN stages, compare Chapter 3 vision tasks, and test Chapter 4 language context and memory with evidence-ready reports.</p></div><div><a class="btn primary" href="neural-network-lab.html">Chapter 2 →</a> <a class="btn" href="chapter-3-machine-vision-lab.html">Chapter 3 →</a> <a class="btn" href="chapter-4-nlp-lab.html">Chapter 4 →</a></div></div></div>`;hero.insertAdjacentElement('afterend',section);}
     }
   }
   if(document.body && page.endsWith('/neural-network-tutorial')){
     const addStyle=(href,attr)=>{if(!document.querySelector(`link[${attr}]`)){const css=document.createElement('link');css.rel='stylesheet';css.href=href;css.setAttribute(attr,'');document.head.appendChild(css);}};
     const addScript=(src,attr)=>{if(!document.querySelector(`script[${attr}]`)){const s=document.createElement('script');s.src=src;s.defer=true;s.setAttribute(attr,'');document.body.appendChild(s);}};
     addStyle('assets/css/neural-enhancements.css?v=20260828e','data-nn-enhancements');
     addStyle('assets/css/neural-coherence-v3.css?v=20260828e','data-nn-coherence');
     addScript('assets/js/neural-enhancements.js?v=20260828e','data-nn-enhancements');
     addScript('assets/js/neural-assignment.js?v=20260828e','data-nn-assignment');
     addScript('assets/js/neural-evidence.js?v=20260828e','data-nn-evidence');
     addScript('assets/js/neural-layout-hotfix-v4.js?v=20260828e','data-nn-layout-hotfix');
   }
 }
})();
