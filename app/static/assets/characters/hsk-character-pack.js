(function(global){
"use strict";

var CAST={
  panda:{name:"Panda",zh:"熊猫",role:"main_coach",weight:46},
  dragon:{name:"Longlong",zh:"龙龙",role:"energy_milestone",weight:16},
  crane:{name:"Hehe",zh:"鹤鹤",role:"grammar_precision",weight:13},
  monkey:{name:"Wuwu",zh:"悟悟",role:"drill_dialogue",weight:13},
  rabbit:{name:"Yueyue",zh:"月月",role:"memory_warning",weight:12}
};
var MOODS=["idle","talk","correct","wrong","celebrate","proud","dismissive","one-heart","loading"];

function safeMood(m){
  m=String(m||"idle").toLowerCase();
  return MOODS.indexOf(m)>=0?m:"idle";
}
function safeId(id){return CAST[id]?id:"panda"}
function svgWrap(id,mood,viewBox,inner,label){
  return '<svg class="hsk-character hsk-character--'+id+' hsk-mood-'+mood+'" viewBox="'+viewBox+'" role="img" aria-label="'+label+'">'
    +inner+'</svg>';
}
function sparks(){
  return '<path class="hc-spark" d="M0 -5 L1.4 -1.4 L5 0 L1.4 1.4 L0 5 L-1.4 1.4 L-5 0 L-1.4 -1.4 Z" transform="translate(18 16)" fill="#E9A916"/>'
    +'<path class="hc-spark" d="M0 -4 L1.1 -1.1 L4 0 L1.1 1.1 L0 4 L-1.1 1.1 L-4 0 L-1.1 -1.1 Z" transform="translate(88 12)" fill="#E9A916"/>'
    +'<path class="hc-spark" d="M0 -3 L.8 -.8 L3 0 L.8 .8 L0 3 L-.8 .8 L-3 0 L-.8 -.8 Z" transform="translate(77 88)" fill="#F2A9B5"/>';
}
function eyes(mood,x1,x2,y,ink){
  if(mood==="celebrate"||mood==="proud"){
    return '<path d="M'+(x1-5)+' '+(y+1)+' q5 -6 10 0" fill="none" stroke="'+ink+'" stroke-width="2.7" stroke-linecap="round"/>'
      +'<path d="M'+(x2-5)+' '+(y+1)+' q5 -6 10 0" fill="none" stroke="'+ink+'" stroke-width="2.7" stroke-linecap="round"/>';
  }
  if(mood==="wrong"||mood==="one-heart"){
    return '<ellipse cx="'+x1+'" cy="'+y+'" rx="3.3" ry="4.4" fill="'+ink+'"/><ellipse cx="'+x2+'" cy="'+y+'" rx="3.3" ry="4.4" fill="'+ink+'"/>'
      +'<path d="M'+(x1-5)+' '+(y-7)+' q5 -3 10 0" stroke="'+ink+'" stroke-width="2" fill="none"/>'
      +'<path d="M'+(x2-5)+' '+(y-7)+' q5 -3 10 0" stroke="'+ink+'" stroke-width="2" fill="none"/>';
  }
  if(mood==="dismissive"){
    return '<path d="M'+(x1-5)+' '+y+' h10" stroke="'+ink+'" stroke-width="2.5" stroke-linecap="round"/>'
      +'<ellipse cx="'+(x2+1)+'" cy="'+y+'" rx="3.2" ry="4" fill="'+ink+'"/>';
  }
  return '<ellipse class="hc-eye" cx="'+x1+'" cy="'+y+'" rx="3.5" ry="4.5" fill="'+ink+'"/>'
    +'<ellipse class="hc-eye" cx="'+x2+'" cy="'+y+'" rx="3.5" ry="4.5" fill="'+ink+'"/>'
    +'<circle cx="'+(x1+1)+'" cy="'+(y-1)+'" r="1" fill="#fff"/><circle cx="'+(x2+1)+'" cy="'+(y-1)+'" r="1" fill="#fff"/>';
}
function mouth(mood,cx,cy,ink,accent){
  if(mood==="talk")return '<g class="hc-mouth"><ellipse cx="'+cx+'" cy="'+cy+'" rx="5.3" ry="4.8" fill="'+accent+'"/><ellipse cx="'+cx+'" cy="'+(cy+2)+'" rx="2.8" ry="1.6" fill="#F49B91"/></g>';
  if(mood==="celebrate"||mood==="correct")return '<path class="hc-mouth" d="M'+(cx-7)+' '+(cy-2)+' q7 10 14 0 q-7 4 -14 0 z" fill="'+accent+'"/>';
  if(mood==="wrong"||mood==="one-heart")return '<path class="hc-mouth" d="M'+(cx-6)+' '+(cy+3)+' q6 -6 12 0" fill="none" stroke="'+ink+'" stroke-width="2.3" stroke-linecap="round"/>';
  if(mood==="dismissive")return '<path class="hc-mouth" d="M'+(cx-6)+' '+cy+' q6 2 12 0" fill="none" stroke="'+ink+'" stroke-width="2.2" stroke-linecap="round"/>';
  return '<path class="hc-mouth" d="M'+(cx-6)+' '+cy+' q6 5 12 0" fill="none" stroke="'+ink+'" stroke-width="2.3" stroke-linecap="round"/>';
}
function loadingBook(x,y){
  return '<g class="hc-loading-prop" transform="translate('+x+' '+y+')"><path d="M-19 -10 q10 -5 19 1 v25 q-9 -6 -19 -1z" fill="#FFF8E8" stroke="#A8782B" stroke-width="2"/>'
    +'<path d="M19 -10 q-10 -5 -19 1 v25 q9 -6 19 -1z" fill="#FFF8E8" stroke="#A8782B" stroke-width="2"/>'
    +'<path d="M0 -9 v25" stroke="#D5A84C" stroke-width="1.5"/></g>';
}

// The lesson rig and the static avatar share the same silhouette. No second head.
function panda(mood,pose,details){
  var I="#29241F",F="#FFFDF7",D="#D9BE94",C="#FFF2D9",A="#9A4036";
  var armL='<path d="M34 70 q-13 3 -14 17 q7 5 13 0 q1 -9 5 -13z" fill="'+I+'"/>';
  var armR='<path d="M66 70 q13 3 14 17 q-7 5 -13 0 q-1 -9 -5 -13z" fill="'+I+'"/>';
  var restingLeft=armL;
  if(mood==="celebrate"||mood==="correct"){armL='<path d="M35 69 q-17 -8 -18 -26 q7 -5 12 1 q2 12 12 18z" fill="'+I+'"/>';armR='<path d="M65 69 q17 -8 18 -26 q-7 -5 -12 1 q-2 12 -12 18z" fill="'+I+'"/>'}
  if(mood==="proud"){armL='<path d="M34 70 q4 14 16 12 q-5 -8 -11 -15z" fill="'+I+'"/>';armR='<path d="M66 70 q-4 14 -16 12 q5 -8 11 -15z" fill="'+I+'"/>'}
  var hands=armL+armR,front="",face=eyes(mood,38,62,38,"#fff");
  var lips=mouth(mood,50,57,I,A);
  if(pose){
    if(pose==="wave")armL=restingLeft;
    hands='<g class="hp-left">'+armL+'</g><g class="hp-right">'+armR+'</g>';
    if(mood==="proud"||pose==="clap"||pose==="think"){
      hands="";
      front='<g class="hp-left"><ellipse cx="40" cy="79" rx="8" ry="6" fill="'+I+'" transform="rotate(25 40 79)"/></g>'
        +'<g class="hp-right"><ellipse cx="60" cy="79" rx="8" ry="6" fill="'+I+'" transform="rotate(-25 60 79)"/></g>';
    }
    if(pose==="correct"&&mood==="proud"){
      // Rounded fist, elbow at the waist. Swing around the shoulder, not the SVG centre.
      hands='<g class="hp-left">'+restingLeft+'</g>';
      front='<g class="hp-right"><path d="M65 68 Q77 67 80 57 L92 58 Q88 79 67 80Z" fill="'+I+'"/>'
        +'<ellipse cx="86" cy="54" rx="9" ry="10" fill="'+I+'"/>'
        +'<path d="M79 59 q4-6 8-3" fill="none" stroke="#554C43" stroke-width="2.6" stroke-linecap="round"/></g>';
    }
    if(pose==="complete"||pose==="streak"||(pose==="correct"&&mood==="correct")){
      hands='<g class="hp-left"><path d="M36 67 Q18 65 11 47" stroke="'+I+'" stroke-width="13" stroke-linecap="round" fill="none"/><circle cx="11" cy="47" r="7.8" fill="'+I+'"/></g>'
        +'<g class="hp-right"><path d="M64 67 Q82 65 89 47" stroke="'+I+'" stroke-width="13" stroke-linecap="round" fill="none"/><circle cx="89" cy="47" r="7.8" fill="'+I+'"/></g>';
    }
    if(pose==="gift"||pose==="trophy"){
      var object=pose==="gift"?
        '<rect x="38" y="74" width="24" height="17" rx="2" fill="#D84A3F"/><rect x="36" y="71" width="28" height="6" rx="2" fill="#ED6554"/>'
        +'<path d="M50 90V71q-10-11-9-3q1 4 9 3q10-11 9-3q-1 4-9 3" fill="none" stroke="#FFD779" stroke-width="3"/>':
        '<path d="M42 72H36Q36 81 45 81M58 72H64Q64 81 55 81M50 80V89M45 89H55" fill="none" stroke="#D18C15" stroke-width="3.5" stroke-linecap="round"/>'
        +'<path d="M40 68H60Q60 84 50 84Q40 84 40 68" fill="#F6BA34"/><path d="M44 71Q44 77 47 79" fill="none" stroke="#FFF2D9" stroke-width="2" stroke-linecap="round"/>';
      front='<g class="hp-prize">'+object+front+'</g>';
    }
    if(mood!=="proud"&&mood!=="celebrate"){
      face="";
      [38,62].forEach(function(x){
        var lift=pose==="surprise"?-1:0;
        var brow=mood==="wrong"?3:pose==="focus"?-2:0;
        var gaze=details?details.gaze||0:0;
        face+='<g class="hp-brow"><path d="M'+(x-4)+' '+(30+lift+(x===38?brow:0))+' q4 '+(-2+(x===38?-brow:brow))+' 8 '+(x===38?-brow:brow)+'" fill="none" stroke="'+F+'" stroke-width="1.7" stroke-linecap="round"/></g>'
          +'<g class="hp-lid"><ellipse cx="'+x+'" cy="39" rx="5.2" ry="6" fill="#fff"/>'
          +'<g class="hp-pupil"'+(gaze?' transform="translate(0 '+gaze+')"':'')+'><ellipse cx="'+x+'" cy="39" rx="3.3" ry="4.25" fill="'+I+'"/><circle cx="'+(x-1)+'" cy="37.6" r="1.15" fill="#fff"/></g></g>';
      });
    }
    if(mood==="wrong")lips=mouth("idle",50,57,I,A);
    if(pose==="surprise")lips='<ellipse cx="50" cy="58" rx="2.7" ry="3.1" fill="'+A+'"/>';
    if(pose==="laugh")lips=mouth("talk",50,57,I,A);
    if(pose==="complete"||pose==="streak"||pose==="correct"){
      lips='<path d="M42 55 Q50 57 58 55 Q57 64 50 64 Q43 64 42 55" fill="'+A+'"/>'
        +'<path d="M45.5 62 Q50 57.5 54.5 62 Q50 65 45.5 62" fill="#F99A8D"/>';
    }
    lips='<g class="hp-jaw">'+lips+'</g>';
  }
  var prop=mood==="loading"?loadingBook(50,82):"";
  if(details){
    if(details.hands!==null)hands=details.hands;
    front=details.front;
    if(details.eyes){
      face='<g class="pd-open-eyes">'+face+'</g><g class="pd-smile">'+eyes("proud",38,62,38,"#fff")+'</g>';
    }
  }
  var body='<ellipse class="hc-shadow" cx="50" cy="103" rx="27" ry="5" fill="#211D17"'+(details?' opacity=".18"':"")+'/>'
    +'<g class="hc-core'+(details?" "+details.core:"")+'">'+hands+'<g class="hp-feet"><ellipse cx="38" cy="98" rx="9" ry="6" fill="'+I+'"/><ellipse cx="62" cy="98" rx="9" ry="6" fill="'+I+'"/></g>'
    +'<g class="hp-torso"><path class="hc-depth" d="M31 96 q-6 -28 9 -39 h22 q16 10 9 39 q-20 9 -40 0z" fill="'+D+'"/>'
    +'<path d="M28 94 q-4 -26 9 -35 h26 q13 9 9 35 q-22 8 -44 0z" fill="'+F+'" stroke="'+I+'" stroke-width="3"/>'
    +'<ellipse cx="50" cy="80" rx="14" ry="10" fill="'+C+'"/><ellipse class="hc-highlight" cx="43" cy="71" rx="9" ry="4" fill="#fff"/>'
    +'</g>'+(details?details.scarf:"")+'<g class="hp-head"><g class="hp-ears"><circle cx="28" cy="18" r="12" fill="'+I+'"/><circle cx="72" cy="18" r="12" fill="'+I+'"/>'
    +'</g><circle cx="50" cy="40" r="29" fill="'+F+'" stroke="'+I+'" stroke-width="3"/>'
    +'<path class="hc-depth" d="M62 14 q17 13 16 28 q-2 18 -19 25 q12 -18 3 -53z" fill="'+D+'"/>'
    +'<ellipse cx="38" cy="38" rx="9" ry="12" fill="'+I+'" transform="rotate(-12 38 38)"/><ellipse cx="62" cy="38" rx="9" ry="12" fill="'+I+'" transform="rotate(12 62 38)"/>'
    +face+'<ellipse cx="50" cy="53" rx="11" ry="8" fill="'+C+'"/>'
    +'<path d="M46 49 q4 -3 8 0 q-2 4 -4 4 q-2 0 -4 -4z" fill="'+I+'"/>'+lips
    +'<ellipse cx="30" cy="50" rx="4.5" ry="3" fill="#F2B4BC"/><ellipse cx="70" cy="50" rx="4.5" ry="3" fill="#F2B4BC"/>'
    +'</g>'+front+prop+(!details&&mood==="celebrate"?sparks():"")+'</g>';
  if(details){
    body=body.replace(/class="hc-depth"/g,'class="hc-depth" opacity=".26"').replace(/class="hc-highlight"/g,'class="hc-highlight" opacity=".72"');
    return '<svg class="'+details.css+'" viewBox="'+details.view+'" width="100%" height="100%" aria-hidden="true" focusable="false">'+body+'</svg>';
  }
  return svgWrap("panda",mood,"0 0 100 110",body,"HSK AI panda");
}


// Wardrobe is presentation only. Callers keep ownership of offer and reward eligibility.
var pandaWardrobeId=0;
function guideDetails(pose){
  var INK="#29241F",RED="#E04A40",RED2="#B23530",DEEP="#D9BE94",CREAM="#FFF2D9";
  function arm(d){return '<path d="'+d+'" fill="none" stroke="'+INK+'" stroke-width="10" stroke-linecap="round"/>'}
  function paw(x,y,r){return '<ellipse cx="'+x+'" cy="'+y+'" rx="7" ry="5.8" fill="'+INK+'" transform="rotate('+r+' '+x+' '+y+')"/>'}
  var notebook='<g class="pd-notebook"><path d="M14 65q14-4 32 3v31q-17-6-32-3Z" fill="'+RED2+'"/><path d="m43 68 4-1v29l-4 1Z" fill="'+CREAM+'"/><path d="M18 65v28" stroke="'+RED+'" stroke-width="2"/>'
    +'<path d="m25 72 12 2m-12 5 9 2" stroke="#F5C5B1" stroke-width="2" stroke-linecap="round"/><path d="M16 76q10-2 12 5q0 7-10 5l-5-4Z" fill="'+INK+'"/></g>';
  var leftArm='<path d="M30 64q-12 4-13 18q7 5 13 1q1-10 4-15Z" fill="'+INK+'"/>';
  var writingArm='<g><path d="M69 73q17 3 22-10l-10-6q-4 9-14 3Z" fill="'+INK+'"/>'
    +'<g transform="rotate(10 85 50)"><path d="m81 32 4-12 4 12Z" fill="'+DEEP+'"/><path d="m83 25 2-5 2 5Z" fill="'+INK+'"/>'
    +'<rect x="81" y="32" width="8" height="33" rx="1" fill="#E9A916"/><path d="M84 35v24" stroke="#FFE28F" stroke-width="2" stroke-linecap="round"/>'
    +'<rect x="81" y="63" width="8" height="8" rx="2" fill="#E791A6"/><path d="M81 64h8" stroke="'+CREAM+'" stroke-width="3"/></g>'
    +'<ellipse cx="84" cy="59" rx="7" ry="5.5" fill="'+INK+'" transform="rotate(-18 84 59)"/></g>';
  var raisedPencil='<g class="pd-pencil"><path d="m80 22 3-9 3 9Z" fill="'+DEEP+'"/><path d="m82 16 1-3 1 3Z" fill="'+INK+'"/>'
    +'<rect x="80" y="22" width="6" height="26" rx="1" fill="#E9A916"/><path d="M82.6 25v18" stroke="#FFE28F" stroke-width="1.6" stroke-linecap="round"/></g>';
  var openBook='<g transform="translate(50 82) scale(1.35)"><path d="M-19 -10q10-5 19 1v25q-9-6-19-1Z" fill="#FFF8E8" stroke="#A8782B" stroke-width="1.6"/>'
    +'<path d="M19 -10q-10-5-19 1v25q9-6 19-1Z" fill="#FFF8E8" stroke="#A8782B" stroke-width="1.6"/><path d="M0 -9v25" stroke="#D5A84C" stroke-width="1.2"/>'
    +'<path d="M-15 -4q6-2 11 1M-15 1q6-2 11 1M4 -3q6-3 11-1M4 2q6-3 11-1" stroke="#D9C7A4" stroke-width="1.1" fill="none" stroke-linecap="round"/></g>';
  var hugBook='<g transform="rotate(-6 50 80)"><rect x="35" y="64" width="30" height="31" rx="3" fill="'+RED2+'"/><rect x="61" y="66" width="3" height="27" fill="'+CREAM+'"/>'
    +'<path d="M39 64v31" stroke="'+RED+'" stroke-width="2"/><path d="m45 72h12m-12 5h9" stroke="#F5C5B1" stroke-width="2" stroke-linecap="round"/></g>';
  var thinkDots='<g fill="'+RED2+'" opacity=".55"><circle cx="81" cy="14" r="2.2"/><circle cx="87.5" cy="6.5" r="3"/><circle cx="95" cy="-1" r="3.8"/></g>';
  var sparks='<g fill="#E9A916"><path d="M0 -5 L1.4 -1.4 L5 0 L1.4 1.4 L0 5 L-1.4 1.4 L-5 0 L-1.4 -1.4 Z" transform="translate(9 18)"/>'
    +'<path d="M0 -4 L1.1 -1.1 L4 0 L1.1 1.1 L0 4 L-1.1 1.1 L-4 0 L-1.1 -1.1 Z" transform="translate(93 16)"/></g>'
    +'<path d="M0 -3 L.8 -.8 L3 0 L.8 .8 L0 3 L-.8 .8 L-3 0 L-.8 -.8 Z" transform="translate(88 92)" fill="#F2A9B5"/>';
  var back="",front="";
  switch(pose){
    case "think": back=leftArm; front=notebook+arm("M70 75Q81 71 67 62")+paw(63,61,-10)+thinkDots; break;
    case "wave": back=leftArm; front=notebook+'<g class="hp-guide-wave">'+arm("M69 72Q84 66 85 47")+paw(85,44,-15)+'</g>'; break;
    case "point": back=leftArm+arm("M69 72Q83 68 83 52"); front=notebook+raisedPencil+paw(83,50,-8); break;
    case "read": back=arm("M31 70Q22 79 31 86")+arm("M69 70Q78 79 69 86"); front=openBook+paw(31,86,20)+paw(69,86,-20); break;
    case "cheer": back=arm("M33 68Q18 60 18 43")+arm("M67 68Q82 60 82 43"); front=paw(18,40,15)+paw(82,40,-15)+sparks; break;
    case "hug": back=arm("M31 70Q27 84 42 86")+arm("M69 70Q73 82 59 82"); front=hugBook+paw(43,85,10)+paw(58,81,-10); break;
    default: back=leftArm; front=notebook+'<g class="pd-writing-arm">'+writingArm+'</g>';
  }
  return {hands:back,front:front,eyes:pose!=="cheer"&&pose!=="hug",gaze:pose==="think"?-1.5:pose==="read"?1.5:0,
    scarf:'<g class="hp-scarf"><path d="M35 65q15 5 30 0l-2 7q-13 4-26 0Z" fill="'+RED+'"/><path d="m57 71 7 1-3 12-7-3Z" fill="'+RED2+'"/></g>',
    core:"pd-core pd-breathe",css:"pd-char hp-guide",view:"0 -4 100 114"};
}
function proDetails(pose,outer){
  // The inline offer owns one document slot (the Trial copy is in a separate
  // iframe); its deterministic ID keeps the same SVG across the handoff.
  // Reusable Pro cards can coexist, so they keep separate SVG gradient IDs.
  var INK="#29241F",uid=outer==="hip-pd"?"hipCard"+pose:"pandaCard"+(++pandaWardrobeId);
  function star(x,y,scale,delay){
    return '<path class="'+outer+'-twinkle" style="animation-delay:'+delay+'s" transform="translate('+x+' '+y+') scale('+scale+')" d="M0 -5 L1.2 -1.2 L5 0 L1.2 1.2 L0 5 L-1.2 1.2 L-5 0 L-1.2 -1.2 Z" fill="#E9A916"/>';
  }
  function arm(d){return '<path d="'+d+'" fill="none" stroke="'+INK+'" stroke-width="10" stroke-linecap="round"/>'}
  function paw(x,y,r){return '<ellipse cx="'+x+'" cy="'+y+'" rx="7" ry="5.8" fill="'+INK+'" transform="rotate('+r+' '+x+' '+y+')"/>'}
  var back="",front="";
    if (pose==="celebrate") {
      back="<path d=\"M30 62 q-15 -7 -17 -23 q6 -6 12 -2 q3 11 11 18 z\" fill=\""+INK+"\"/><path d=\"M70 62 q15 -7 17 -23 q-6 -6 -12 -2 q-3 11 -11 18 z\" fill=\""+INK+"\"/>";
      front=sparks();
    } else if (pose==="pro"||pose==="gift") {
      // Both paws present a card from its lower corners: a gold Pro card on
      // the limit screen, a red ticket only for the server-verified offer.
      var gift=pose==="gift";
      back=arm("M31 68 Q24 82 34 88")+arm("M69 68 Q76 82 66 88");
      front="<defs><linearGradient id=\""+uid+"\" x1=\"0\" y1=\"0\" x2=\"1\" y2=\"1\">"
        +(gift?"<stop offset=\"0\" stop-color=\"#F0675C\"/><stop offset=\"1\" stop-color=\"#C93A31\"/>"
              :"<stop offset=\"0\" stop-color=\"#F8D376\"/><stop offset=\".55\" stop-color=\"#E9A916\"/><stop offset=\"1\" stop-color=\"#D18C0B\"/>")
        +"</linearGradient></defs>"
        +"<g transform=\"rotate(-4 50 79)\"><rect x=\"30\" y=\"66\" width=\"40\" height=\"24\" rx=\"5\" fill=\"url(#"+uid+")\" stroke=\""+(gift?"#A92E27":"#B9790A")+"\" stroke-width=\"1.2\"/>"
        +"<path d=\"M34 69.6 h32\" stroke=\""+(gift?"#FFC9C2":"#FFF1C4")+"\" stroke-width=\"1.2\" stroke-linecap=\"round\" opacity=\".8\"/>"
        +"<text x=\"50\" y=\"82\" text-anchor=\"middle\" font-size=\""+(gift?"10":"11")+"\" font-weight=\"900\" letter-spacing=\".4\" fill=\""+(gift?"#fff":"#4A3200")+"\" font-family=\"-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif\">"+(gift?"−20%":"PRO")+"</text></g>"
        +paw(34,89,10)+paw(66,88,-10)+star(11,22,.7,0)+star(90,18,.56,.45);
    } else if (pose==="read") {
      back=arm("M31 70 Q22 79 31 86")+arm("M69 70 Q78 79 69 86");
      front="<g transform=\"translate(50 82) scale(1.35)\"><path d=\"M-19 -10q10-5 19 1v25q-9-6-19-1Z\" fill=\"#FFF8E8\" stroke=\"#A8782B\" stroke-width=\"1.6\"/>"
        +"<path d=\"M19 -10q-10-5-19 1v25q9-6 19-1Z\" fill=\"#FFF8E8\" stroke=\"#A8782B\" stroke-width=\"1.6\"/><path d=\"M0 -9v25\" stroke=\"#D5A84C\" stroke-width=\"1.2\"/>"
        +"<path d=\"M-15 -4q6-2 11 1M-15 1q6-2 11 1M4 -3q6-3 11-1M4 2q6-3 11-1\" stroke=\"#D9C7A4\" stroke-width=\"1.1\" fill=\"none\" stroke-linecap=\"round\"/></g>"
        +paw(31,86,20)+paw(69,86,-20);
    }
  return {hands:back,front:front,eyes:false,scarf:"",gaze:pose==="read"?1.5:0,
    core:outer+(pose==="celebrate"?"-core "+outer+"-bounce":"-core "+outer+"-breathe"),
    css:outer+"-char hp-pro",view:"-6 -8 112 116"};
}
function pandaWardrobe(outfit,pose,animated){
  if(outfit==="guide"){
    var smile=pose==="cheer"||pose==="hug";
    return panda(smile?"proud":pose==="point"||pose==="wave"?"correct":"idle",pose||"write",guideDetails(pose));
  }
  if(outfit==="pro"||outfit==="offer"){
    // Only an existing offer owner may choose the red ticket; generic Pro cannot.
    if(pose!=="celebrate"&&pose!=="read"&&!(outfit==="offer"&&pose==="gift"))pose="pro";
    return panda(pose==="celebrate"?"celebrate":pose==="gift"?"correct":"idle",pose,proDetails(pose,outfit==="pro"?"hpp":"hip-pd"));
  }
  if(outfit==="course"&&["happy","celebrate","talk"].indexOf(pose)>=0){
    var mood=pose==="celebrate"?"celebrate":"idle"; // no simulated talking mouth
    var props={hands:null,front:mood==="celebrate"?sparks():"",eyes:false,scarf:"",
      core:animated===false?"pd-core":"pd-core "+(mood==="celebrate"?"pd-bounce":"pd-breathe"),
      css:"pd-char hp-course pd-mood-"+pose,view:"0 0 100 106"};
    return panda(mood,"idle",props);
  }
  return "";
}

function dragon(mood){
  var R="#D84A3F",R2="#A92F2A",G="#F1BE4A",I="#30251F",C="#FFF3D7";
  var body='<ellipse class="hc-shadow" cx="61" cy="104" rx="34" ry="5" fill="#211D17"/>'
    +'<g class="hc-core"><path d="M79 95 C42 107 24 89 36 72 C48 56 80 70 74 52 C68 34 40 42 34 58" fill="none" stroke="'+R2+'" stroke-width="21" stroke-linecap="round"/>'
    +'<path d="M79 92 C46 102 31 87 41 74 C51 62 75 73 69 53 C64 39 45 44 39 58" fill="none" stroke="'+R+'" stroke-width="15" stroke-linecap="round"/>'
    +'<path d="M77 91 C49 97 39 86 46 76 C52 68 69 76 64 54" fill="none" stroke="'+G+'" stroke-width="4" stroke-linecap="round" opacity=".8"/>'
    +'<path d="M31 58 q-12 -9 -8 -22 l8 6 q-2 -13 8 -20 l4 10 q6 -13 17 -11 l-1 11 q14 -6 20 4 l-9 7 q11 4 8 14 l-12 -2" fill="'+R+'" stroke="'+R2+'" stroke-width="2.5" stroke-linejoin="round"/>'
    +'<ellipse cx="50" cy="51" rx="23" ry="19" fill="'+R+'"/><ellipse class="hc-highlight" cx="42" cy="43" rx="10" ry="6" fill="#F37A6D"/>'
    +'<path d="M34 34 l-8 -13 l14 7 M63 33 l9 -14 l-2 16" fill="'+G+'" stroke="'+I+'" stroke-width="2" stroke-linejoin="round"/>'
    +'<ellipse cx="39" cy="48" rx="7" ry="8" fill="'+C+'"/><ellipse cx="61" cy="48" rx="7" ry="8" fill="'+C+'"/>'
    +eyes(mood,40,60,48,I)
    +'<ellipse cx="50" cy="61" rx="14" ry="9" fill="'+C+'"/><circle cx="44" cy="59" r="1.6" fill="'+I+'"/><circle cx="56" cy="59" r="1.6" fill="'+I+'"/>'
    +mouth(mood,50,65,I,"#742820")
    +'<path d="M30 58 q-14 1 -20 -6 M31 62 q-14 6 -21 3 M70 58 q14 1 20 -6 M69 62 q14 6 21 3" fill="none" stroke="'+I+'" stroke-width="1.4" stroke-linecap="round"/>'
    +(mood==="loading"?loadingBook(57,87):"")+(mood==="celebrate"?sparks():"")+'</g>';
  return svgWrap("dragon",mood,"0 0 110 112",body,"HSK AI Chinese dragon");
}

function crane(mood){
  var W="#FFFDF8",S="#D8D7D2",I="#28231F",R="#D74A42",B="#E8B84B";
  var wing=mood==="celebrate"?'<path d="M48 69 q-27 -20 -34 -3 q15 12 35 15z" fill="'+W+'" stroke="'+I+'" stroke-width="2"/><path d="M55 69 q28 -20 35 -3 q-16 12 -36 15z" fill="'+W+'" stroke="'+I+'" stroke-width="2"/>':'<path d="M42 71 q-20 3 -22 19 q16 2 29 -7z" fill="'+W+'" stroke="'+I+'" stroke-width="2"/><path d="M59 71 q18 4 20 18 q-14 3 -27 -6z" fill="'+W+'" stroke="'+I+'" stroke-width="2"/>';
  var body='<ellipse class="hc-shadow" cx="51" cy="105" rx="25" ry="4" fill="#211D17"/><g class="hc-core">'
    +'<path d="M50 93 q-4 11 -3 15 M58 92 q3 11 2 16" stroke="#9E7040" stroke-width="3" stroke-linecap="round"/>'
    +'<path d="M44 108 h-10 M46 108 h8 M60 108 h-7 M60 108 h11" stroke="#9E7040" stroke-width="2" stroke-linecap="round"/>'
    +wing+'<ellipse cx="52" cy="77" rx="23" ry="20" fill="'+W+'" stroke="'+I+'" stroke-width="2.4"/>'
    +'<path class="hc-depth" d="M57 59 q18 8 18 23 q-8 14 -24 15 q12 -17 6 -38z" fill="'+S+'"/>'
    +'<path d="M53 64 C44 49 46 34 52 25 C57 17 65 18 69 25 C62 31 61 42 64 58" fill="'+W+'" stroke="'+I+'" stroke-width="2.5"/>'
    +'<circle cx="61" cy="25" r="10" fill="'+W+'" stroke="'+I+'" stroke-width="2.4"/><path d="M55 17 q7 -8 14 0" fill="'+R+'"/>'
    +eyes(mood,59,64,25,I)
    +'<path d="M70 25 l18 4 l-18 5z" fill="'+B+'" stroke="'+I+'" stroke-width="1.7"/>'
    +mouth(mood,62,33,I,R)
    +(mood==="loading"?loadingBook(48,83):"")+(mood==="celebrate"?sparks():"")+'</g>';
  return svgWrap("crane",mood,"0 0 100 112",body,"HSK AI red-crowned crane");
}

function monkey(mood){
  var F="#D7A250",D="#9D6B35",I="#30251E",C="#FFE4BB",A="#8C3E32";
  var tail='<path d="M76 78 q23 -7 18 12 q-5 17 -21 8" fill="none" stroke="'+D+'" stroke-width="9" stroke-linecap="round"/>';
  var arms=mood==="celebrate"?'<path d="M34 70 q-15 -10 -13 -26" stroke="'+D+'" stroke-width="10" stroke-linecap="round"/><path d="M66 70 q15 -10 13 -26" stroke="'+D+'" stroke-width="10" stroke-linecap="round"/>':'<path d="M34 70 q-12 6 -10 18" stroke="'+D+'" stroke-width="10" stroke-linecap="round"/><path d="M66 70 q12 6 10 18" stroke="'+D+'" stroke-width="10" stroke-linecap="round"/>';
  var body='<ellipse class="hc-shadow" cx="50" cy="104" rx="28" ry="5" fill="#211D17"/><g class="hc-core">'+tail+arms
    +'<ellipse cx="50" cy="79" rx="25" ry="23" fill="'+F+'" stroke="'+I+'" stroke-width="2.6"/>'
    +'<ellipse class="hc-depth" cx="60" cy="82" rx="13" ry="18" fill="'+D+'"/>'
    +'<ellipse cx="38" cy="99" rx="9" ry="6" fill="'+D+'"/><ellipse cx="62" cy="99" rx="9" ry="6" fill="'+D+'"/>'
    +'<circle cx="25" cy="39" r="10" fill="'+D+'"/><circle cx="75" cy="39" r="10" fill="'+D+'"/>'
    +'<ellipse cx="50" cy="43" rx="27" ry="25" fill="'+F+'" stroke="'+I+'" stroke-width="2.6"/>'
    +'<path class="hc-highlight" d="M31 35 q19 -22 38 0 q-6 -7 -10 1 q-9 -8 -18 0 q-5 -8 -10 -1z" fill="#F0C77D"/>'
    +'<ellipse cx="50" cy="47" rx="18" ry="17" fill="'+C+'"/>'
    +eyes(mood,42,58,43,I)+'<ellipse cx="50" cy="51" rx="4" ry="3" fill="'+I+'"/>'
    +mouth(mood,50,57,I,A)
    +(mood==="loading"?loadingBook(51,84):"")+(mood==="celebrate"?sparks():"")+'</g>';
  return svgWrap("monkey",mood,"0 0 105 112",body,"HSK AI golden monkey");
}

function rabbit(mood){
  var W="#F8F3E8",D="#DDD0BD",I="#302A24",P="#E9A8B2",J="#55A47A",A="#8D4038";
  var ears='<ellipse cx="37" cy="20" rx="10" ry="22" fill="'+W+'" stroke="'+I+'" stroke-width="2.4" transform="rotate(-8 37 20)"/><ellipse cx="63" cy="20" rx="10" ry="22" fill="'+W+'" stroke="'+I+'" stroke-width="2.4" transform="rotate(8 63 20)"/><ellipse cx="37" cy="20" rx="4" ry="15" fill="'+P+'" opacity=".7"/><ellipse cx="63" cy="20" rx="4" ry="15" fill="'+P+'" opacity=".7"/>';
  var body='<ellipse class="hc-shadow" cx="50" cy="105" rx="27" ry="5" fill="#211D17"/><g class="hc-core">'+ears
    +'<ellipse cx="50" cy="80" rx="25" ry="23" fill="'+W+'" stroke="'+I+'" stroke-width="2.6"/><path class="hc-depth" d="M58 59 q18 10 16 29 q-9 11 -24 14 q12 -20 8 -43z" fill="'+D+'"/>'
    +'<ellipse cx="34" cy="100" rx="10" ry="6" fill="'+W+'" stroke="'+I+'" stroke-width="2"/><ellipse cx="66" cy="100" rx="10" ry="6" fill="'+W+'" stroke="'+I+'" stroke-width="2"/>'
    +'<circle cx="50" cy="48" r="27" fill="'+W+'" stroke="'+I+'" stroke-width="2.6"/><ellipse class="hc-highlight" cx="41" cy="37" rx="10" ry="6" fill="#fff"/>'
    +eyes(mood,41,59,47,I)+'<path d="M46 55 q4 -3 8 0 q-2 4 -4 4 q-2 0 -4 -4z" fill="'+P+'"/>'
    +mouth(mood,50,62,I,A)
    +'<path d="M69 71 q12 4 15 15 q-8 4 -15 -2z" fill="'+W+'" stroke="'+I+'" stroke-width="2"/>'
    +'<circle cx="80" cy="89" r="7" fill="'+J+'"/><path d="M80 82 v14 M73 89 h14" stroke="#D9F0E3" stroke-width="1.5" opacity=".7"/>'
    +(mood==="loading"?loadingBook(49,84):"")+(mood==="celebrate"?sparks():"")+'</g>';
  return svgWrap("rabbit",mood,"0 0 100 112",body,"HSK AI jade rabbit");
}

function render(id,mood,opts){
  id=safeId(id);mood=safeMood(mood);opts=opts||{};
  if(id==="dragon")return dragon(mood);
  if(id==="crane")return crane(mood);
  if(id==="monkey")return monkey(mood);
  if(id==="rabbit")return rabbit(mood);
  return panda(mood);
}
function mount(el,id,mood,opts){
  if(typeof el==="string")el=document.querySelector(el);
  if(!el)return null;
  el.innerHTML=render(id,mood,opts);
  return el.querySelector(".hsk-character");
}
function info(id){id=safeId(id);var out={};for(var k in CAST[id])out[k]=CAST[id][k];out.id=id;return out}
function list(){return Object.keys(CAST).map(info)}

global.HSKCharacters={
  version:"1.0.0-phase1",
  cast:CAST,
  moods:MOODS.slice(),
  list:list,
  info:info,
  pandaWardrobe:pandaWardrobe,
  pandaRig:function(mood,pose){return panda(safeMood(mood),pose||"idle")},
  render:render,
  mount:mount
};
})(window);
