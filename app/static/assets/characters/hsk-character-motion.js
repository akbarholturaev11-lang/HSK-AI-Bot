(function(global){
"use strict";

var DUR={
  pop:560,
  jump:720,
  laugh:820,
  proud:620,
  dismiss:720,
  wrong:540,
  oneHeart:980,
  celebrate:1080,
  loader:1200,
  exit:520,
  land:820
};

function reduced(){
  try{return !!(global.matchMedia&&global.matchMedia("(prefers-reduced-motion: reduce)").matches)}
  catch(e){return false}
}
function host(target){
  if(typeof target==="string")target=document.querySelector(target);
  if(!target)return null;
  if(target.classList&&target.classList.contains("hsk-character"))return target.parentElement||target;
  return target;
}
function character(target){
  var h=host(target);
  if(!h)return null;
  return h.classList&&h.classList.contains("hsk-character")?h:h.querySelector(".hsk-character");
}
function core(target){
  var c=character(target);
  return c&&(c.querySelector(".hc-core")||c);
}
function animate(el,frames,opts){
  if(!el||reduced()||!el.animate)return Promise.resolve();
  try{
    var a=el.animate(frames,opts);
    return a.finished?Promise.resolve(a.finished).catch(function(){}):new Promise(function(r){setTimeout(r,Number(opts.duration||0))});
  }catch(e){return Promise.resolve()}
}
function stage(target){
  var h=host(target);
  if(!h)return null;
  if(h.classList&&h.classList.contains("hsk-character-stage"))return h;
  return h.closest&&h.closest(".hsk-character-stage")||h;
}
function cleanupNodes(root,selector){
  if(!root)return;
  root.querySelectorAll(selector).forEach(function(n){n.remove()});
}
function burst(target,count){
  var root=stage(target);if(!root||reduced())return;
  cleanupNodes(root,".hcm-burst");
  var colors=["#E04A40","#E9A916","#2FA06A","#2E86C1","#F2A9B5"];
  count=Math.max(8,Math.min(30,Number(count||16)));
  for(var i=0;i<count;i++){
    var p=document.createElement("i");p.className="hcm-burst";p.style.background=colors[i%colors.length];root.appendChild(p);
    var a=Math.random()*Math.PI*2,d=58+Math.random()*65,rot=Math.round(Math.random()*420-210);
    if(p.animate)p.animate([
      {opacity:0,transform:"translate(-50%,-50%) scale(.35) rotate(0)"},
      {opacity:1,offset:.18,transform:"translate(-50%,-50%) scale(1) rotate("+Math.round(rot*.25)+"deg)"},
      {opacity:0,transform:"translate(calc(-50% + "+Math.round(Math.cos(a)*d)+"px),calc(-50% + "+Math.round(Math.sin(a)*d)+"px)) scale(.72) rotate("+rot+"deg)"}
    ],{duration:760+Math.round(Math.random()*220),easing:"cubic-bezier(.2,.75,.25,1)"});
    setTimeout((function(node){return function(){node.remove()}})(p),1100);
  }
}
function warningRing(target){
  var root=stage(target);if(!root||reduced())return;
  cleanupNodes(root,".hcm-ring,.hcm-heart");
  var r=document.createElement("i");r.className="hcm-ring";root.appendChild(r);
  var h=document.createElement("span");h.className="hcm-heart";h.textContent="♥";h.style.color="#E04A40";root.appendChild(h);
  if(r.animate)r.animate([
    {opacity:0,transform:"scale(.55)"},
    {opacity:.65,offset:.25,transform:"scale(.9)"},
    {opacity:0,transform:"scale(1.55)"}
  ],{duration:900,easing:"ease-out"});
  if(h.animate)h.animate([
    {opacity:0,transform:"translateX(-50%) translateY(8px) scale(.55)"},
    {opacity:1,offset:.28,transform:"translateX(-50%) translateY(0) scale(1.18)"},
    {opacity:0,transform:"translateX(-50%) translateY(-16px) scale(.9)"}
  ],{duration:920,easing:"cubic-bezier(.2,.8,.3,1)"});
  setTimeout(function(){r.remove();h.remove()},1050);
}
function setBusy(target,on){
  var root=stage(target);if(root&&root.classList)root.classList.toggle("hcm-busy",!!on)
}
function play(target,kind,opts){
  opts=opts||{};kind=String(kind||"pop");
  var c=character(target),k=core(target);if(!c||!k)return Promise.resolve();
  if(reduced())return Promise.resolve();
  var p;
  setBusy(target,opts.busy===true);
  if(kind==="jump"){
    p=animate(k,[
      {transform:"translateY(0) scale(1)"},
      {transform:"translateY(5px) scaleY(.88) scaleX(1.08)",offset:.16},
      {transform:"translateY(-24px) scaleY(1.08) scaleX(.96)",offset:.48,easing:"cubic-bezier(.18,.8,.25,1)"},
      {transform:"translateY(2px) scaleY(.94) scaleX(1.04)",offset:.82},
      {transform:"translateY(0) scale(1)"}
    ],{duration:DUR.jump,easing:"ease-out"});
  }else if(kind==="laugh"){
    p=animate(k,[
      {transform:"translateY(0) rotate(0)"},
      {transform:"translateY(-4px) rotate(-4deg)",offset:.2},
      {transform:"translateY(0) rotate(4deg)",offset:.38},
      {transform:"translateY(-3px) rotate(-3deg)",offset:.56},
      {transform:"translateY(0) rotate(3deg)",offset:.74},
      {transform:"translateY(0) rotate(0)"}
    ],{duration:DUR.laugh,easing:"ease-in-out"});
  }else if(kind==="proud"){
    p=animate(k,[
      {transform:"translateY(0) rotate(0) scale(1)"},
      {transform:"translateY(-5px) rotate(3deg) scale(1.03)",offset:.38},
      {transform:"translateY(-4px) rotate(1deg) scale(1.025)",offset:.72},
      {transform:"translateY(0) rotate(0) scale(1)"}
    ],{duration:DUR.proud,easing:"cubic-bezier(.2,.75,.25,1)"});
  }else if(kind==="dismiss"){
    p=animate(k,[
      {transform:"translateX(0) rotate(0)"},
      {transform:"translateX(-5px) rotate(-5deg)",offset:.34},
      {transform:"translateX(-3px) rotate(-3deg)",offset:.7},
      {transform:"translateX(0) rotate(0)"}
    ],{duration:DUR.dismiss,easing:"ease-in-out"});
  }else if(kind==="wrong"){
    p=animate(k,[
      {transform:"translateX(0) rotate(0) scale(1)"},
      {transform:"translateX(-7px) rotate(-3deg) scale(.98)",offset:.23},
      {transform:"translateX(6px) rotate(2deg)",offset:.43},
      {transform:"translateX(-3px) rotate(-1deg)",offset:.62},
      {transform:"translateX(2px) rotate(0)",offset:.8},
      {transform:"translateX(0) scale(1)"}
    ],{duration:DUR.wrong,easing:"ease-out"});
  }else if(kind==="oneHeart"){
    warningRing(target);
    p=animate(k,[
      {transform:"scale(1) translateX(0)"},
      {transform:"scale(.96) translateX(-4px)",offset:.12},
      {transform:"scale(1.07) translateX(4px)",offset:.27},
      {transform:"scale(.98) translateX(-3px)",offset:.42},
      {transform:"scale(1.05) translateX(2px)",offset:.58},
      {transform:"scale(1) translateX(0)",offset:.78},
      {transform:"scale(1)"}
    ],{duration:DUR.oneHeart,easing:"ease-out"});
  }else if(kind==="celebrate"){
    burst(target,opts.particles||20);
    p=animate(k,[
      {transform:"translateY(0) scale(1) rotate(0)"},
      {transform:"translateY(6px) scaleY(.86) scaleX(1.09)",offset:.12},
      {transform:"translateY(-28px) scale(1.08) rotate(-5deg)",offset:.4,easing:"cubic-bezier(.16,.82,.26,1)"},
      {transform:"translateY(-8px) scale(1.02) rotate(4deg)",offset:.63},
      {transform:"translateY(3px) scaleY(.93) scaleX(1.05) rotate(0)",offset:.84},
      {transform:"translateY(0) scale(1)"}
    ],{duration:DUR.celebrate,easing:"ease-out"});
  }else if(kind==="loader"){
    p=animate(k,[
      {transform:"translateY(0) rotate(-1deg) scale(1)"},
      {transform:"translateY(-5px) rotate(1.5deg) scale(1.015)",offset:.5},
      {transform:"translateY(0) rotate(-1deg) scale(1)"}
    ],{duration:DUR.loader,easing:"ease-in-out",iterations:1});
  }else if(kind==="exit"){
    p=animate(c,[
      {opacity:1,transform:"translateY(0) scale(1)"},
      {opacity:1,transform:"translateY(-7px) scale(1.04)",offset:.28},
      {opacity:0,transform:"translateY(-24px) scale(.86)"}
    ],{duration:DUR.exit,easing:"cubic-bezier(.3,.1,.6,1)"});
  }else if(kind==="land"){
    p=animate(c,[
      {opacity:0,transform:"translateY(-110px) scale(.88)"},
      {opacity:1,transform:"translateY(7px) scaleY(.78) scaleX(1.15)",offset:.58},
      {transform:"translateY(-8px) scaleY(1.04) scaleX(.98)",offset:.78},
      {transform:"translateY(0) scale(1)"}
    ],{duration:DUR.land,easing:"cubic-bezier(.2,.75,.3,1)"});
  }else{
    p=animate(k,[
      {opacity:0,transform:"translateY(12px) scale(.62)"},
      {opacity:1,transform:"translateY(-7px) scale(1.08)",offset:.58},
      {transform:"translateY(0) scale(1)"}
    ],{duration:DUR.pop,easing:"cubic-bezier(.2,.85,.25,1)"});
  }
  return Promise.resolve(p).then(function(){setBusy(target,false)});
}
function moodForReaction(reaction){
  return {
    correct:"correct",
    jump:"correct",
    laugh:"celebrate",
    proud:"proud",
    dismiss:"dismissive",
    wrong:"wrong",
    oneHeart:"one-heart",
    celebrate:"celebrate",
    loader:"loading",
    land:"celebrate",
    pop:"idle"
  }[reaction]||"idle";
}
function effectForReaction(reaction){
  return {correct:"jump",oneHeart:"oneHeart"}[reaction]||reaction;
}
function react(target,id,reaction,opts){
  opts=opts||{};
  if(global.HSKCharacters&&typeof global.HSKCharacters.mount==="function"){
    global.HSKCharacters.mount(target,id,moodForReaction(reaction),opts);
  }
  return play(target,effectForReaction(reaction),opts);
}

// Presentation boundary: this controller cannot grant rewards, advance a card,
// record attempts, own audio playback or hold up the Continue action.
var pandaTracks=new WeakMap();
var pandaPoses={
  idle:"idle",wait:"idle",think:"idle",listen:"idle",talk:"talk",wave:"correct",
  focus:"idle",surprise:"idle",laugh:"celebrate",proud:"proud",clap:"proud",
  correct:"correct",wrong:"wrong",streak:"celebrate",complete:"celebrate",
  dance:"celebrate",celebrate:"celebrate",trophy:"proud",gift:"proud"
};
function pandaStop(host){
  var state=pandaTracks.get(host);
  if(!state)return;
  state.jobs.forEach(function(job){job.cancel()});
  state.jobs=[];
  if(state.cleanup)state.cleanup();
  state.cleanup=null;
  host.removeAttribute("data-panda-scene");
}
function pandaScene(host,event){
  var kind=event&&event.kind,pack=global.HSKCharacters;
  if(!host||!pack||!pack.pandaRig||!Object.prototype.hasOwnProperty.call(pandaPoses,kind))return false;
  var state=pandaTracks.get(host)||{jobs:[],last:{},lastResult:null};
  // The owning card must explicitly reset a reaction. A late audio callback
  // or idle request must not replace an answer or a confirmed result.
  var achievement=kind==="complete"||kind==="gift"||kind==="trophy";
  var rank=achievement?4:kind==="streak"?3:["correct","wrong"].indexOf(kind)>=0?2:
    ["talk","listen"].indexOf(kind)>=0?1:0;
  if(!event.reset&&host.dataset.pandaScene&&rank<state.rank)return true;
  if(achievement&&(!event.confirmed||!event.resultId))return false;
  if(achievement&&state.lastResult===event.resultId)event=Object.assign({},event,{still:true});
  pandaStop(host);
  state.rank=rank;
  pandaTracks.set(host,state);
  var variant=state.last[kind]?0:1;
  if(!event.still)state.last[kind]=variant;
  var mood=pandaPoses[kind];
  if(kind==="correct"&&variant)mood="proud";
  try{
    host.innerHTML=pack.pandaRig(mood,kind);
    var svg=host.firstElementChild;
    svg.style.pointerEvents="none";
    svg.querySelectorAll(".hc-core,.hc-mouth,.hc-spark").forEach(function(part){
      part.style.animation="none";
      if(!part.classList.contains("hc-spark"))part.style.transform="none";
    });
    host.dataset.pandaScene=kind;
    if(achievement)state.lastResult=event.resultId;
    if(event.still||reduced()||!svg.animate)return true;
    var pref=global.matchMedia&&global.matchMedia("(prefers-reduced-motion: reduce)");
    function freeze(){
      state.jobs.forEach(function(job){job.cancel()});
      state.jobs=[];
    }
    if(pref&&pref.addEventListener){
      pref.addEventListener("change",freeze);
      state.cleanup=function(){pref.removeEventListener("change",freeze)};
    }
    function move(selector,origin,frames,ms,delay){
      svg.querySelectorAll(selector).forEach(function(node){
        node.style.transformBox="view-box";node.style.transformOrigin=origin;
        var keys=frames.map(function(transform){
          return {transform:transform||"none",easing:"cubic-bezier(.32,.06,.27,1)"};
        });
        state.jobs.push(node.animate(keys,{duration:ms,delay:delay||0,iterations:1}));
      });
    }
    function nod(angle,ms){
      move(".hp-head","50px 62px",["","rotate("+angle+"deg) translateY(2px)","translateY(-1px)",""],ms);
      move(".hp-ears","50px 22px",["","rotate("+(-angle/2)+"deg)",""],ms*.8,ms*.16);
    }
    function arms(angle,ms){
      move(".hp-left","34px 68px",["","rotate("+(-angle)+"deg)","rotate(3deg)",""],ms);
      move(".hp-right","66px 68px",["","rotate("+angle+"deg)","rotate(-3deg)",""],ms,45);
    }
    function blink(delay){
      move(".hp-lid","50px 39px",["","scaleY(.08)",""],142,delay);
    }
    function leap(height,ms){
      move(".hc-core","50px 104px",["","scale(1.036,.94)","translateY(-"+height+"px) scale(.97,1.025)",
        "translateY(-"+height*.8+"px)","scale(1.055,.935)","scale(.99,1.01)",""],ms);
      move(".hc-shadow","50px 103px",["","scaleX(1.05)","scaleX(.68)","scaleX(.71)","scaleX(1.12)","",""],ms);
      move(".hp-feet","50px 94px",["","rotate(6deg)",""],ms*.48,ms*.22);
      move(".hp-ears","50px 23px",["","translateY(1px)","translateY(-2px)",""],ms*.7,ms*.26);
    }
    function cheerFace(ms){
      move(".hp-jaw","50px 56px",["scaleY(.18)","scaleY(.22)","scaleY(1.13)","scaleY(.88)",""],ms);
      move(".hp-ears","50px 25px",["","translateY(2px)","translateY(-2.4px)","translateY(1px)",""],ms*.77,ms*.14);
    }
    // A short gather, a single upward punch and an off-axis recovery. The
    // learner can already continue as soon as their answer is registered.
    function fistPump(){
      move(".hc-core","50px 100px",["","rotate(-7deg) scale(1.05,.91)",
        "translate(3px,-4px) rotate(7deg)","translateY(-1px) rotate(4deg)","rotate(-2deg)",""],640);
      move(".hp-head","50px 62px",["","rotate(-5deg) translateY(2px)",
        "rotate(-14deg) translateY(-2px)","rotate(-9deg)","rotate(4deg)",""],620,20);
      move(".hp-right","66px 73px",["rotate(102deg) scale(.76)","rotate(132deg) scale(.82)",
        "rotate(-10deg) scale(1.06)","rotate(-4deg)","rotate(11deg)",""],640);
      move(".hp-left","34px 70px",["","rotate(-12deg)","rotate(54deg)","rotate(31deg)",""],540,65);
      cheerFace(565);
    }
    function victoryJump(ms){
      // Ground remains fixed. Sweeping paws fan out while airborne. Feet
      // kick in opposite directions, then tuck back beneath the landing.
      move(".hc-core","50px 99px",["","scale(1.09,.84) rotate(-4deg)",
        "translate(-3px,-13px) scale(.95,1.055) rotate(-6deg)",
        "translate(3px,-21px) rotate(6deg)","translate(4px,-16px) rotate(5deg)",
        "scale(1.1,.85) rotate(2deg)","translateY(-4px) scale(.985,1.025)","scale(1.01,.99)",""],ms);
      move(".hc-shadow","50px 103px",["","scaleX(1.14)","scaleX(.65)","scaleX(.42)","scaleX(.51)",
        "scaleX(1.18)","scaleX(.92)","",""],ms);
      move(".hp-head","50px 62px",["","translateY(3px) rotate(6deg)","rotate(10deg)",
        "rotate(-11deg)","rotate(-4deg)","translateY(3px)","rotate(4deg)",""],ms*.88,48);
      move(".hp-left","35px 66px",["rotate(-84deg)","rotate(-114deg)","rotate(-36deg)",
        "rotate(11deg)","rotate(6deg)","rotate(-54deg)","rotate(4deg)",""],ms*.93);
      move(".hp-right","65px 66px",["rotate(84deg)","rotate(114deg)","rotate(36deg)",
        "rotate(-11deg)","rotate(-6deg)","rotate(54deg)","rotate(-4deg)",""],ms*.93,56);
      move(".hp-feet ellipse:first-child","38px 98px",["","translate(-9px,-5px) rotate(38deg)",""],ms*.44,ms*.17);
      move(".hp-feet ellipse:last-child","62px 98px",["","translate(8px,-3px) rotate(-30deg)",""],ms*.44,ms*.2);
      cheerFace(ms*.74);
    }
    var side=variant?1:-1;
    switch(kind){
      case "idle":case "wait":case "focus":case "think":case "listen":
        move(".hp-torso","50px 98px",["","scale(1.02,1.04)",""],2300);
        move(".hp-head","50px 62px",["","translateY(-1.6px) rotate("+
          (kind==="listen"?9:kind==="think"?-7:side*2)+"deg)",""],2300);
        move(".hp-pupil","50px 39px",["","translate("+side+"px,"+(kind==="think"?-1:1)+"px)",""],1180,200);
        blink(variant?1510:1330);
        if(kind==="think")move(".hp-right","65px 73px",["","translate(-7px,-14px)","translate(-7px,-14px)",""],1950);
        if(kind==="listen")move(".hp-ears","50px 26px",["","scaleY(1.17)",""],650,210);
        break;
      case "wave":
        nod(-5,880);
        move(".hp-right","66px 69px",["","rotate(19deg)","rotate(-6deg)","rotate(22deg)","rotate(-4deg)",""],900);
        blink(600);break;
      case "wrong":
        nod(side*7,745);blink(400);
        move(variant?".hp-right":".hp-left",variant?"66px 70px":"34px 70px",
          ["","rotate("+(-side*42)+"deg)",""],630,110);break;
      case "correct":
        if(variant)fistPump();
        else{
          leap(9,690);blink(286);nod(-9,600);
          move(".hp-left","34px 68px",["rotate(-82deg)","rotate(-120deg)","rotate(-15deg)","rotate(6deg)",""],620);
          move(".hp-right","66px 68px",["rotate(82deg)","rotate(120deg)","rotate(15deg)","rotate(-6deg)",""],620,55);
        }
        break;
      case "streak":case "complete":case "celebrate":
        var big=kind==="complete";
        if(big)victoryJump(1140);
        else{
          leap(10,760);arms(variant?32:22,690);
          move(".hp-head","50px 62px",["","rotate("+side*8+"deg)",""],610,58);
        }
        svg.querySelectorAll(".hc-spark").forEach(function(node,i){
          state.jobs.push(node.animate([{opacity:0},{opacity:1},{opacity:.38},{opacity:1}],
            {duration:440,delay:135+i*85}));
        });
        break;
      case "surprise":
        move(".hp-brow","50px 30px",["","translateY(-2px)",""],460);
        move(".hp-head","50px 60px",["","translateY(-3px) scale(1.03)",""],650);break;
      case "gift":case "trophy":
        move(".hp-prize","50px 81px",["translateY(7px) scale(.82)","translateY(3px)",
          kind==="gift"?"scale(1.11)":"translateY(-5px) rotate(6deg)","translateY(1px)",""],885);
        nod(variant?4:-4,630);break;
      case "clap":
        move(".hp-left","40px 79px",["","translateX(4px)","","translateX(4px)",""],630);
        move(".hp-right","60px 79px",["","translateX(-4px)","","translateX(-4px)",""],630);
        nod(-4,650);break;
      case "proud":nod(-5,540);break;
      case "laugh":
        move(".hp-head","50px 62px",["","translateY(-3px)","","translateY(-2px)",""],650);
        move(".hp-jaw","50px 57px",["","scaleY(.4)","","scaleY(.5)",""],650);break;
      case "dance":
        move(".hc-core","50px 95px",["","rotate(-9deg)","rotate(9deg)","rotate(-7deg)","rotate(5deg)",""],1240);
        arms(19,1130);break;
      case "talk":
        // No simulated speech: only cue intervals on the caller's playback clock.
        var media=event.media,cues=event.cues;
        var jaw=svg.querySelector(".hp-jaw");
        function sync(){
          var open=!media.paused&&!media.ended&&!reduced()&&cues.some(function(pair){
            return media.currentTime>=pair[0]&&media.currentTime<pair[1];
          });
          jaw.setAttribute("transform",open?"":"translate(0 57) scale(1 .14) translate(0 -57)");
        }
        if(media&&Array.isArray(cues)&&cues.length&&cues.every(function(c){return Array.isArray(c)&&c.length===2&&isFinite(c[0])&&c[1]>c[0]})){
          var release=state.cleanup,events=["timeupdate","seeked","play","pause","ended"];
          events.forEach(function(k){media.addEventListener(k,sync)});
          state.cleanup=function(){
            if(release)release();
            events.forEach(function(k){media.removeEventListener(k,sync)});
          };
          sync();
        }
        break;
    }
    return true;
  }catch(error){
    pandaStop(host);
    if(svg&&host.contains(svg)){
      host.dataset.pandaScene=kind;
      return true; // The authored pose remains visible without Web Animations.
    }
    return false; // missing/mixed asset or unsupported browser: legacy renderer
  }
}

global.HSKCharacterMotion={
  pandaScene:pandaScene,
  pandaStop:pandaStop,
  version:"1.0.0-phase2",
  durations:DUR,
  reduced:reduced,
  play:play,
  react:react,
  burst:burst,
  warningRing:warningRing
};
})(window);
