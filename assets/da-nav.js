/* Progressive enhancement for the header. The checkbox and details controls also work without JavaScript. */
(function(){
  document.documentElement.classList.remove("da-nojs");
  function init(){
    var nav=document.querySelector(".da-topnav.da-nav2"); if(!nav)return;
    var cb=nav.querySelector(".da-menu-cb"), label=nav.querySelector(".da-menu-btn"), control=cb;
    if(cb&&label){
      control=document.createElement("button");
      control.type="button";
      control.className="da-menu-btn";
      control.innerHTML=label.innerHTML;
      control.setAttribute("aria-controls","da-menu");
      label.parentNode.replaceChild(control,label);
      cb.tabIndex=-1;
      cb.setAttribute("aria-hidden","true");
      var sync=function(){control.setAttribute("aria-expanded",cb.checked?"true":"false");};
      control.addEventListener("click",function(){cb.checked=!cb.checked;sync();});
      cb.addEventListener("change",sync);
      sync();
    }
    var lists=[].slice.call(nav.querySelectorAll("details.da-listen"));
    document.addEventListener("click",function(e){
      lists.forEach(function(d){if(d.open&&!d.contains(e.target))d.open=false;});
    });
    document.addEventListener("keydown",function(e){
      if(e.key!=="Escape")return;
      var opened=lists.filter(function(d){return d.open;});
      if(opened.length){
        opened.forEach(function(d){d.open=false;d.querySelector("summary").focus();});
        return;
      }
      if(cb&&cb.checked&&window.matchMedia("(max-width:820px)").matches){
        cb.checked=false;cb.dispatchEvent(new Event("change"));control.focus();
      }
    });
    lists.forEach(function(d){
      d.addEventListener("focusout",function(e){
        if(d.open&&e.relatedTarget&&!d.contains(e.relatedTarget))d.open=false;
      });
    });
  }
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();
})();
