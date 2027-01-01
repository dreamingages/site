
(function(){
  document.querySelectorAll(".ix-catalog").forEach(function(root){
    var form=root.querySelector(".ix-search"), input=form.querySelector("input");
    var status=root.querySelector(".ix-status"), groups=[].slice.call(root.querySelectorAll(".ix-era"));
    var featured=root.querySelector(".ix-section"), noun=root.getAttribute("data-ix-kind")==="article"?"articles":"guides";
    var items=[].slice.call(root.querySelectorAll(".ix-card")), previous=null;
    function norm(s){return (s||"").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"");}
    function run(){
      var terms=norm(input.value).trim().split(/\s+/).filter(Boolean), active=terms.length>0, total=0;
      var disclosures=[].slice.call(root.querySelectorAll("details.ix-more"));
      if(active&&previous===null)previous=disclosures.map(function(d){return d.open;});
      items.forEach(function(item){
        var hay=norm(item.getAttribute("data-ix-search"));
        var ok=terms.every(function(t){return hay.indexOf(t)!==-1;});
        item.hidden=!ok;
        if(ok)total++;
      });
      featured.hidden=active&&!featured.querySelector(".ix-card:not([hidden])");
      groups.forEach(function(g){
        var n=g.querySelectorAll(".ix-card:not([hidden])").length;
        g.hidden=!n;
        var c=g.querySelector(".ix-count"), count=active?n:Number(c.getAttribute("data-total"));
        c.textContent=count+" "+(count===1?noun.slice(0,-1):noun);
        var more=g.querySelector(".ix-more");
        if(more){
          var hiddenCount=more.querySelectorAll(".ix-card:not([hidden])").length;
          more.hidden=active&&!hiddenCount;
          if(active)more.open=hiddenCount>0;
        }
      });
      if(!active&&previous!==null){
        disclosures.forEach(function(d,i){d.open=previous[i];});
        previous=null;
      }
      status.textContent=active?(total?total+" of "+items.length+" "+noun+" match your search.":"No "+noun+" match your search. Try another title or place."):"";
    }
    form.hidden=false;
    form.addEventListener("submit",function(e){e.preventDefault();run();});
    input.addEventListener("input",run);
    input.addEventListener("keydown",function(e){if(e.key==="Escape"){input.value="";run();}});
    function revealHash(){
      var id;
      try{id=decodeURIComponent(location.hash.slice(1));}catch(e){return;}
      var el=id&&document.getElementById(id);
      if(!el)return;
      var changed=false,d=el.closest("details");
      while(d){if(!d.open){d.open=true;changed=true;}d=d.parentElement.closest("details");}
      if(changed)el.scrollIntoView();
    }
    window.addEventListener("hashchange",revealHash);
    revealHash();
  });
})();
