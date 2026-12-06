/* Dreaming Ages: instant search, month jump chips, "Show more" paging (12 at a time) and collapsible items for month-grouped lists. No dependencies. */
(function(){
  var root=document.querySelector("[data-grp-list]"); if(!root) return;
  var STEP=parseInt(root.getAttribute("data-step"),10)||12, shown=STEP;
  var q=document.getElementById("da-q"), status=document.getElementById("da-status"), none=document.getElementById("da-none"), allBtn=document.getElementById("da-all"), more=document.getElementById("da-show-more"), moreWrap=more&&(more.closest(".da-more")||more);
  var groups=[].slice.call(root.querySelectorAll(".da-grp")), items=[].slice.call(root.querySelectorAll(".da-item"));
  var chips=[].slice.call(document.querySelectorAll(".da-jump a"));
  var total=items.length;
  function norm(s){return (s||"").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"")}
  function terms(){return norm(q.value).split(/\s+/).filter(Boolean)}
  function render(){
    var t=terms(), idx=0, vis=0, matches=0;
    items.forEach(function(it){
      var hay=it.getAttribute("data-search"), ok=t.every(function(x){return hay.indexOf(x)>-1}), show;
      if(ok) matches++;
      show=ok&&(t.length>0||idx<shown);   /* search looks at every item, shown or not */
      if(ok) idx++;
      it.hidden=!show; if(show) vis++;
      if(t.length&&show&&matches<=3) it.open=true;
    });
    groups.forEach(function(g){
      var n=g.querySelectorAll(".da-item:not([hidden])").length; g.hidden=!n;
      var c=g.querySelector(".cnt"); if(c) c.textContent=n;
      var chip=chips.filter(function(a){return a.getAttribute("data-grp")===g.getAttribute("data-grp")})[0];
      if(chip){var all=g.querySelectorAll(".da-item").length,m=0;
        [].forEach.call(g.querySelectorAll(".da-item"),function(i){if(!t.length||t.every(function(x){return i.getAttribute("data-search").indexOf(x)>-1}))m++});
        chip.hidden=!m; var s=chip.querySelector("span"); if(s) s.textContent=m;}
    });
    none.hidden=vis>0;
    var left=matches-vis; moreWrap.hidden=left<=0||t.length>0;
    status.textContent=t.length?(matches+" of "+total+" reading lists match."):(left>0?("Showing "+vis+" newest of "+total+" reading lists."):"");
  }
  q.addEventListener("input",function(){ if(!terms().length) items.forEach(function(i){i.open=false}); render()});
  q.addEventListener("keydown",function(ev){if(ev.key==="Escape"){q.value="";render()}});
  more.addEventListener("click",function(){shown+=STEP;render();var first=items.filter(function(i){return !i.hidden})[shown-STEP]; if(first){var s=first.querySelector("summary"); if(s) s.focus({preventScroll:false})}});
  allBtn.addEventListener("click",function(){
    var open=allBtn.getAttribute("aria-expanded")!=="true";
    items.forEach(function(i){if(!i.hidden) i.open=open});
    allBtn.setAttribute("aria-expanded",open?"true":"false"); allBtn.textContent=open?"Close all":"Open all";
  });
  function reveal(g){var last=0; items.forEach(function(it,i){if(g.contains(it)) last=i+1}); if(last>shown) shown=Math.ceil(last/STEP)*STEP; render()}
  chips.forEach(function(a){a.addEventListener("click",function(ev){
    var t=document.getElementById(a.getAttribute("href").slice(1)); if(!t) return;
    ev.preventDefault(); if(!terms().length) reveal(t);
    t.scrollIntoView({behavior:window.matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth",block:"start"});
    try{history.replaceState(null,"","#"+t.id)}catch(e){}
  })});
  function fromHash(){var h=location.hash.slice(1); if(!h) return; var t=document.getElementById(h); if(t&&t.classList.contains("da-grp")){reveal(t);t.scrollIntoView()}}
  var qs=new URLSearchParams(location.search).get("q"); if(qs) q.value=qs;
  render(); fromHash(); window.addEventListener("hashchange",fromHash);
})();

/* /episodes/ and /companions/: #da-filter search + Show more (12 at a time). Search includes hidden items. */
(function(){
  var q=document.getElementById("da-filter");
  var items=[].slice.call(document.querySelectorAll("[data-search]"));
  var dated=items.filter(function(el){return !el.classList.contains("open-now-item")});
  var sections=document.querySelectorAll("section.month, section.era, section.open-now");
  var status=document.getElementById("da-filter-status");
  var more=document.getElementById("da-show-more");
  var wrap=more && (more.closest(".da-more") || more);
  var STEP=(more && parseInt(more.getAttribute("data-step"),10)) || 12;
  var shown=STEP;
  function run(){
    var s=q ? (q.value||"").trim().toLowerCase() : "";
    var matches=0;
    items.forEach(function(el){
      var ok=!s || (el.getAttribute("data-search")||"").indexOf(s)!==-1;
      if(ok) matches++;
      var pinned=el.classList.contains("open-now-item");
      var idx=dated.indexOf(el);
      el.hidden = s ? !ok : (!pinned && idx>=shown);
    });
    sections.forEach(function(sec){
      sec.hidden=!sec.querySelector("[data-search]:not([hidden])");
    });
    if(status) status.textContent=s ? (matches===1 ? "1 match" : matches+" matches") : "";
    if(wrap) wrap.hidden = !!s || shown>=dated.length;
  }
  if(more) more.addEventListener("click", function(){ shown+=STEP; run(); });
  if(q) q.addEventListener("input", run);
  run();
})();
