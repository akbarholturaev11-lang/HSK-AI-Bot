(function(global){
"use strict";

var active=null;
function copy(lang){
  var M={
    uz:{title:"Dars tayyorlanmoqda",sub:"Panda siz bilan boshlaydi"},
    ru:{title:"Готовим урок",sub:"Панда уже ждёт вас"},
    tj:{title:"Дарс омода мешавад",sub:"Панда шуморо интизор аст"}
  };
  return M[lang]||M.uz;
}
/* opts.showAfterMs / opts.minVisibleMs (the learner PWA passes 300/300):
   for the first showAfterMs nothing new is visible. The overlay is there but
   transparent, so a second tap cannot start a second session. A session ready
   by then opens directly with no panda. Once the panda is visible it stays at
   least minVisibleMs. Without these options the entry is unchanged (720 ms,
   120 ms under reduced motion). */
function make(opts){
  opts=opts||{};
  if(active&&active.cancel)active.cancel(true);
  var lang=opts.lang||"uz",c=copy(lang),id=opts.character||"panda";
  var showAfter=Math.max(0,Number(opts.showAfterMs)||0);
  var root=document.createElement("div");
  root.className="hsk-entry-overlay"+(showAfter?" is-waiting":"");
  root.setAttribute("role","status");
  root.setAttribute("aria-live","polite");
  root.innerHTML='<div class="hsk-entry-card"><div class="hsk-entry-character hsk-character-stage" data-entry-character></div>'
    +'<div class="hsk-entry-title">'+c.title+'</div><div class="hsk-entry-sub">'+c.sub+'</div>'
    +'<div class="hcm-loader-dots hsk-entry-dots" aria-hidden="true"><i></i><i></i><i></i></div></div>';
  document.body.appendChild(root);
  var charHost=root.querySelector("[data-entry-character]");
  if(global.HSKCharacters)global.HSKCharacters.mount(charHost,id,"loading");
  var started=Date.now(),shownAt=0,finished=false,revealTimer=0,removeTimer=0,showTimer=0;
  function appear(){
    shownAt=Date.now();
    root.classList.remove("is-waiting");
    if(global.HSKCharacterMotion)global.HSKCharacterMotion.play(charHost,"pop");
  }
  function detach(){
    if(root.parentNode)root.parentNode.removeChild(root);
    if(active===api)active=null;
  }
  if(showAfter)showTimer=setTimeout(function(){if(!finished)appear()},showAfter);
  else appear();
  var api={
    root:root,
    reveal:function(build){
      if(finished)return;
      if(!shownAt){
        // Ready before the panda was due: open the session at once.
        finished=true;clearTimeout(showTimer);
        try{if(typeof build==="function")build()}finally{detach()}
        return;
      }
      var reduceMotion=!!(global.HSKCharacterMotion&&global.HSKCharacterMotion.reduced&&global.HSKCharacterMotion.reduced());
      var minimum=opts.minVisibleMs!=null?Math.max(0,Number(opts.minVisibleMs)||0):(reduceMotion?120:720);
      var minVisible=Math.max(0,minimum-(Date.now()-(showAfter?shownAt:started)));
      clearTimeout(revealTimer);
      revealTimer=setTimeout(function(){
        if(finished)return;
        if(typeof build==="function")build();
        if(!reduceMotion&&global.HSKCharacterMotion)global.HSKCharacterMotion.play(charHost,"exit");
        requestAnimationFrame(function(){
          requestAnimationFrame(function(){
            if(finished)return;
            root.classList.add("is-revealing");
            removeTimer=setTimeout(function(){
              finished=true;
              if(root.parentNode)root.parentNode.removeChild(root);
              if(active===api)active=null;
            },430);
          });
        });
      },minVisible);
    },
    cancel:function(immediate){
      if(finished)return;
      finished=true;clearTimeout(revealTimer);clearTimeout(removeTimer);clearTimeout(showTimer);
      root.classList.add("is-cancelled");
      setTimeout(function(){
        if(root.parentNode)root.parentNode.removeChild(root);
        if(active===api)active=null;
      },immediate?0:190);
    }
  };
  active=api;return api;
}

global.HSKLessonPresentation={
  version:"1.0.1-phase3",
  beginLessonEntry:make,
  cancelEntry:function(){if(active&&active.cancel)active.cancel()},
  currentEntry:function(){return active}
};
})(window);
