/* HSK AI Learning Loop scene settings.
   Original, deliberately calm flat backdrops for the eleven reviewed scene
   places. Each setting has a back layer (behind the cast member) and a front
   layer (in front of the cast member's feet), so the canonical character
   stands inside the place. Backdrops show the place only: never a state that
   could carry an answer (weather, time, objects named in the dialogue).
   Presentation only: no lesson, grading or network logic. */
(function(global){
"use strict";
var W=390,H=236,CJK="Songti SC,STSong,Noto Serif SC,serif";
function layer(cls,inner){
  return '<svg class="ss-layer '+cls+'" viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="xMidYMax slice" aria-hidden="true" focusable="false">'+inner+'</svg>';
}
function rect(x,y,w,h,fill,rx,extra){return '<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'"'+(rx?' rx="'+rx+'"':'')+' fill="'+fill+'"'+(extra||'')+'/>'}
function text(x,y,size,fill,body,extra){return '<text x="'+x+'" y="'+y+'" font-size="'+size+'" fill="'+fill+'" font-family="'+CJK+'" font-weight="700" text-anchor="middle"'+(extra||'')+'>'+body+'</text>'}
function lantern(x,y,s){
  return '<g class="ss-sway" style="transform-origin:'+x+'px 0px">'
    +'<line x1="'+x+'" y1="0" x2="'+x+'" y2="'+(y-13*s)+'" stroke="#9A7A5A" stroke-width="1.4"/>'
    +rect(x-6*s,y-16*s,12*s,4*s,"#D9B15A",1.5)
    +'<ellipse cx="'+x+'" cy="'+y+'" rx="'+(15*s)+'" ry="'+(12.5*s)+'" fill="#D9675C"/>'
    +'<path d="M'+(x-7*s)+' '+(y-10*s)+' q-3.5 '+(10*s)+' 0 '+(20*s)+' M'+(x+7*s)+' '+(y-10*s)+' q3.5 '+(10*s)+' 0 '+(20*s)+'" stroke="#B9524A" stroke-width="1.2" fill="none" opacity=".6"/>'
    +rect(x-6*s,y+11*s,12*s,4*s,"#D9B15A",1.5)
    +'<path d="M'+x+' '+(y+15*s)+' v'+(8*s)+'" stroke="#D9B15A" stroke-width="2" stroke-linecap="round"/></g>';
}
function steam(x,y,d){return '<path class="ss-steam" style="animation-delay:'+d+'s" d="M'+x+' '+y+' q-4 -6 0 -11 q4 -5 0 -11" stroke="#FFFFFF" stroke-width="2.4" fill="none" stroke-linecap="round"/>'}
function cup(x,y){return '<path d="M'+(x-8)+' '+y+' h16 l-2 12 q-6 3.5 -12 0z" fill="#FFFDF7" stroke="#A88664" stroke-width="1.4"/><path d="M'+(x-5)+' '+(y+4)+' h10" stroke="#8FBFA4" stroke-width="1.8"/>'}
function plant(x,y,s){
  s=s||1;
  return '<path d="M'+(x-9*s)+' '+y+' h'+(18*s)+' l-2.5 '+(16*s)+' h'+(-13*s)+'z" fill="#C9A27E"/>'
    +'<path d="M'+x+' '+y+' q-'+(14*s)+' -'+(16*s)+' -'+(6*s)+' -'+(34*s)+' M'+x+' '+y+' q'+(3*s)+' -'+(22*s)+' '+(14*s)+' -'+(30*s)+' M'+x+' '+y+' q-'+(20*s)+' -'+(6*s)+' -'+(24*s)+' -'+(18*s)+'" stroke="#8FBF9F" stroke-width="'+(4.5*s)+'" fill="none" stroke-linecap="round"/>';
}
function windowPane(x,y,w,h,sky,hills){
  var id="ssWin"+x+"_"+y;
  return '<defs><clipPath id="'+id+'"><rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="6"/></clipPath></defs>'
    +'<g clip-path="url(#'+id+')">'+rect(x,y,w,h,sky||"#D8EAEE")
    +(hills===false?'':'<path d="M'+x+' '+(y+h*.78)+' q'+(w*.25)+' -'+(h*.22)+' '+(w*.5)+' -'+(h*.05)+' q'+(w*.25)+' -'+(h*.2)+' '+(w*.5)+' 0 v'+(h*.3)+' h-'+w+'z" fill="#BFD8C6"/>')+'</g>'
    +rect(x,y,w,h,"none",6,' stroke="#B9A184" stroke-width="5"')
    +'<path d="M'+(x+w/2)+' '+y+' v'+h+' M'+x+' '+(y+h/2)+' h'+w+'" stroke="#B9A184" stroke-width="2.5"/>';
}
function counter(top,fill,edge){
  return rect(0,top+8,W,H-top,fill)+rect(0,top,W,11,edge,2)+rect(0,top+11,W,2,"#000",0,' opacity=".07"');
}

/* ---- the eleven reviewed places ---- */
var S={};
S.classroom=function(){
  var back=rect(0,0,W,H,"#EEF0E6")+rect(0,150,W,86,"#E3E6D8")
    +rect(138,34,196,92,"#3F5A4C",8)+rect(144,40,184,80,"none",5,' stroke="#55705F" stroke-width="2"')
    +'<path d="M162 66 h70 M162 82 h96 M162 98 h54" stroke="#F3F1E6" stroke-width="2.6" stroke-linecap="round" opacity=".5"/>'
    +rect(132,126,208,6,"#B9A184",3)
    +rect(352,34,26,74,"#FFFDF7",3,' stroke="#C9A27E" stroke-width="2"')+'<path d="M356 92 q6 -14 10 -6 q4 -12 8 -2 v12 h-18z" fill="#BFD8C6"/>';
  var front=counter(176,"#B88C62","#CFA57A")
    +rect(232,156,56,8,"#D98B7E",1.5)+rect(236,148,48,8,"#8FB6CF",1.5)+rect(234,164,52,8,"#E6C67A",1.5);
  return {back:back,front:front,icon:"school"};
};
S.cafe=function(){
  var back=rect(0,0,W,H,"#F3E7D3")+rect(0,138,W,98,"#E6CFB0")
    +'<g stroke="#DCC29F" stroke-width="2">'+[40,100,160,220,280,340].map(function(x){return '<line x1="'+x+'" y1="140" x2="'+x+'" y2="'+H+'"/>'}).join("")+'</g>'+rect(0,134,W,5,"#C9A27E")
    +'<defs><clipPath id="ssCafeMoon"><circle cx="304" cy="84" r="46"/></clipPath></defs>'
    +'<g clip-path="url(#ssCafeMoon)">'+rect(258,38,92,92,"#D8EAEE")+'<path d="M258 112 q22 -20 46 -6 q20 -16 46 -2 v30 h-92z" fill="#BFD8C6"/></g>'
    +'<circle cx="304" cy="84" r="46" fill="none" stroke="#B48A62" stroke-width="7"/>'
    +'<path d="M304 38 v92 M258 84 h92" stroke="#B48A62" stroke-width="2" opacity=".7"/>'
    +rect(150,40,72,54,"#4A3D33",6)+text(186,60,11,"#E6C67A","菜单")
    +'<path d="M162 72 h48 M162 82 h36" stroke="#E9DFD0" stroke-width="2" stroke-linecap="round" opacity=".6"/>'
    +lantern(244,40,.8);
  var front=counter(178,"#B57E4E","#D09A66")
    +cup(318,164)+cup(344,164)+steam(318,159,0)+steam(344,159,1.3);
  return {back:back,front:front,icon:"cup"};
};
S.restaurant=function(){
  var back=rect(0,0,W,H,"#F4E3D9")+rect(0,146,W,90,"#EAD2C3")
    +'<g stroke="#E0B9A8" stroke-width="2" fill="none" opacity=".9"><rect x="236" y="30" width="120" height="104" rx="6"/>'
    +'<path d="M236 64 h120 M236 98 h120 M276 30 v104 M316 30 v104"/></g>'
    +'<g transform="rotate(45 176 70)">'+rect(154,48,44,44,"#D9675C",4)+'</g>'+text(176,79,22,"#FFF3E6","福")
    +lantern(216,42,.75)+lantern(372,38,.7);
  var front=rect(0,186,W,50,"#A9674A")+'<ellipse cx="195" cy="186" rx="230" ry="18" fill="#C98A64"/>'
    +'<ellipse cx="262" cy="176" rx="26" ry="8" fill="#FFFDF7" stroke="#C9A27E" stroke-width="1.4"/>'
    +'<ellipse cx="256" cy="172" rx="6" ry="4" fill="#F3E1C4"/><ellipse cx="268" cy="171" rx="6" ry="4" fill="#F3E1C4"/><ellipse cx="262" cy="175" rx="6" ry="4" fill="#F3E1C4"/>'
    +'<path d="M300 182 l40 -14 M304 184 l40 -14" stroke="#8C5A3C" stroke-width="2.4" stroke-linecap="round"/>';
  return {back:back,front:front,icon:"bowl"};
};
S.library=function(){
  var tones=["#D9A99A","#9FC5B0","#A9C3D9","#E6CF9A","#C9B8A6","#B7A3C9","#E2B9A0"],books="",seed=11;
  function r(){seed=(seed*1103515245+12345)&0x7fffffff;return seed/0x7fffffff}
  [24,70].forEach(function(top){var x=18;while(x<228){var w=8+Math.floor(r()*6),h=28+Math.floor(r()*10);books+=rect(x,top+40-h,w,h,tones[Math.floor(r()*tones.length)],1.5);x+=w+1.5}});
  var back=rect(0,0,W,H,"#F0E8DA")+rect(0,150,W,86,"#E5DACA")
    +rect(10,16,228,108,"#C9A27E",4)+rect(14,20,220,100,"#B48A62")+books
    +rect(12,64,224,4,"#D8B994")+rect(12,110,224,4,"#D8B994")
    +windowPane(268,52,94,82)
    +'<g class="ss-sway" style="transform-origin:315px 0px"><path d="M297 0 v14 M333 0 v14" stroke="#9A7A5A" stroke-width="1.4"/>'+rect(281,14,68,25,"#C2574F",4)+text(315,32,13,"#FFF3E6","图书馆")+'</g>';
  var front=counter(178,"#A9774E","#C99468")
    +'<path d="M182 176 q13 -7 26 0 q13 -7 26 0 v3 h-52z" fill="#FFFDF7" stroke="#A88664" stroke-width="1.3"/>'
    +'<path d="M286 178 v-24" stroke="#6E6253" stroke-width="2.6"/><path d="M273 156 q13 -16 26 0z" fill="#8FBF9F"/>'
    +'<ellipse class="ss-glow" cx="286" cy="174" rx="22" ry="5" fill="#FFF0C2"/>';
  return {back:back,front:front,icon:"books"};
};
S.home=function(){
  var back=rect(0,0,W,H,"#F2EADF")+rect(0,156,W,80,"#E7DCCB")
    +windowPane(262,30,96,96)+'<path d="M256 26 q8 54 0 108 h12 q-6 -54 0 -108z M364 26 q-8 54 0 108 h-12 q6 -54 0 -108z" fill="#E3B4A6"/>'
    +rect(250,22,120,5,"#B9A184",2)
    +rect(150,48,70,50,"#FFFDF7",4,' stroke="#C9A27E" stroke-width="4"')+'<path d="M156 90 q14 -20 28 -6 q12 -14 30 -2 v10 h-58z" fill="#BFD8C6"/><circle cx="200" cy="64" r="6" fill="#F3D9A6"/>'
    +plant(372,156,.9);
  var front='<path d="M-6 236 v-56 q0 -14 14 -14 h196 q14 0 14 14 v56z" fill="#8FB6A4"/>'+rect(-6,180,232,18,"#A9C9B8",9)
    +'<circle cx="196" cy="188" r="11" fill="#E6C67A"/>'+rect(250,206,120,30,"#C9A27E",3)+rect(244,198,132,10,"#D8B994",3);
  return {back:back,front:front,icon:"home"};
};
S.street=function(){
  var back='<defs><linearGradient id="ssStreetSky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#D9ECF2"/><stop offset="1" stop-color="#F4F1E6"/></linearGradient></defs>'
    +rect(0,0,W,H,"url(#ssStreetSky)")
    +rect(150,52,80,128,"#E6D8C6")+rect(232,30,74,150,"#D9CDBE")+rect(308,64,90,116,"#E9DCCB")
    +'<g fill="#F7F2E8">'+[[160,64],[190,64],[160,96],[190,96],[160,128],[190,128],[244,44],[274,44],[244,78],[274,78],[244,112],[274,112],[320,78],[352,78],[320,110],[352,110]].map(function(p){return rect(p[0],p[1],18,20,"#F7F2E8",2)}).join("")+'</g>'
    +'<path d="M300 140 h96 l-8 14 h-80z" fill="#D9675C"/><path d="M308 154 h80" stroke="#FFFDF7" stroke-width="2" stroke-dasharray="8 8"/>'
    +'<path d="M110 186 v-92" stroke="#7E7466" stroke-width="3.5"/><path d="M110 96 q14 -8 22 0" stroke="#7E7466" stroke-width="3" fill="none"/><circle cx="132" cy="99" r="4.5" fill="#F3D9A6"/>'
    +'<circle cx="52" cy="112" r="34" fill="#A9CDB4"/><circle cx="34" cy="128" r="24" fill="#95BFA3"/><path d="M50 188 v-50" stroke="#9A7A5A" stroke-width="6"/>'
    +rect(0,180,W,56,"#DCD5C8");
  var front=rect(0,198,W,38,"#CFC6B6")+rect(0,194,W,6,"#E8E2D6")+'<path d="M0 222 h390" stroke="#BDB3A2" stroke-width="2" stroke-dasharray="26 18"/>';
  return {back:back,front:front,icon:"street"};
};
S.shop=function(){
  var tones=["#D9A99A","#9FC5B0","#A9C3D9","#E6CF9A","#C9B8A6"],goods="";
  [[54,"box"],[102,"jar"]].forEach(function(row,ri){for(var i=0;i<9;i++){var x=150+i*24,c=tones[(i+ri*2)%tones.length];
    goods+=row[1]==="box"?rect(x,row[0],18,24,c,2):'<path d="M'+(x+2)+' '+(row[0]+24)+' v-16 q0 -6 7 -6 q7 0 7 6 v16z" fill="'+c+'"/>'+rect(x+3,row[0]-1,12,5,"#C9B8A6",2)}});
  var back=rect(0,0,W,H,"#F3EEE4")+rect(0,150,W,86,"#E6DFD2")
    +rect(140,44,232,108,"#D8C8B2",4)+rect(144,48,224,100,"#EDE4D6")+goods
    +rect(142,78,228,4,"#C9B39A")+rect(142,126,228,4,"#C9B39A")
    +'<g fill="#FFFDF7" stroke="#C9B39A" stroke-width="1">'+[168,240,312].map(function(x){return rect(x,132,22,11,"#FFFDF7",2)}).join("")+'</g>'
    +rect(290,8,76,28,"#2F8F6A",6)+text(328,28,15,"#FFFDF7","商店");
  var front=counter(180,"#B9A184","#D3BFA4")+rect(266,152,54,28,"#5C6670",4)+rect(272,158,42,12,"#9FC5B0",2)+rect(330,166,40,14,"#E6CF9A",3);
  return {back:back,front:front,icon:"bag"};
};
S.office=function(){
  var back=rect(0,0,W,H,"#ECEFEF")+rect(0,152,W,84,"#E1E5E4")
    +'<defs><clipPath id="ssOfficeWin"><rect x="236" y="26" width="132" height="104" rx="6"/></clipPath></defs>'
    +'<g clip-path="url(#ssOfficeWin)">'+rect(236,26,132,104,"#D8EAEE")
    +'<g fill="#C3D3DA">'+rect(244,70,20,60)+rect(268,52,24,78)+rect(296,82,18,48)+rect(318,60,26,70)+rect(348,90,20,40)+'</g></g>'
    +rect(236,26,132,104,"none",6,' stroke="#B7C0C2" stroke-width="5"')+'<path d="M302 26 v104" stroke="#B7C0C2" stroke-width="3"/>'
    +rect(140,40,80,60,"#FFFFFF",4,' stroke="#C9D0D2" stroke-width="2"')+'<path d="M150 88 l16 -14 l14 8 l20 -22 l12 6" stroke="#6FA7C4" stroke-width="2.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
    +plant(372,152,.85);
  var front=counter(180,"#A89A8A","#C6B9A8")
    +rect(330,160,18,18,"#FFFDF7",3,' stroke="#A88664" stroke-width="1.4"')+steam(339,156,.4);
  return {back:back,front:front,icon:"briefcase"};
};
S.park=function(){
  var back='<defs><linearGradient id="ssParkSky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#D9ECF2"/><stop offset="1" stop-color="#F2F2E4"/></linearGradient></defs>'
    +rect(0,0,W,H,"url(#ssParkSky)")
    +'<path d="M0 132 q60 -40 120 -14 q60 -34 130 -4 q70 -30 140 6 v120 h-390z" fill="#C9DECF"/>'
    +'<g transform="translate(300 74)"><path d="M-30 18 q30 -26 60 0z" fill="#C2574F"/><path d="M-22 18 v34 M22 18 v34" stroke="#9A6B4A" stroke-width="4"/>'+rect(-28,50,56,5,"#B48A62")+'</g>'
    +'<circle cx="150" cy="118" r="28" fill="#A9CDB4"/><path d="M150 160 v-24" stroke="#9A7A5A" stroke-width="5"/>'
    +rect(0,160,W,76,"#B8D4BE");
  var front='<path d="M0 236 v-34 q60 -16 130 -6 q80 10 140 -4 q70 -12 120 4 v40z" fill="#9FC5AA"/>'
    +'<path d="M150 236 q40 -26 120 -40" stroke="#E9DFC9" stroke-width="18" fill="none" stroke-linecap="round"/>';
  return {back:back,front:front,icon:"tree"};
};
S.sport=function(){
  var back='<defs><linearGradient id="ssSportSky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#D9ECF2"/><stop offset="1" stop-color="#F2F2E4"/></linearGradient></defs>'
    +rect(0,0,W,H,"url(#ssSportSky)")
    +'<path d="M0 120 h390" stroke="#C9C2B4" stroke-width="2"/><g stroke="#C9C2B4" stroke-width="1.6">'+[0,30,60,90,120,150,180,210,240,270,300,330,360].map(function(x){return '<path d="M'+x+' 120 l30 -30 M'+(x+30)+' 120 l-30 -30"/>'}).join("")+'</g>'
    +'<path d="M0 90 h390" stroke="#C9C2B4" stroke-width="2"/>'
    +rect(0,130,W,106,"#9FC5AA");
  var front=rect(0,184,W,52,"#D99A82")+'<path d="M0 198 h390 M0 214 h390 M0 230 h390" stroke="#F3E6DC" stroke-width="2"/>';
  return {back:back,front:front,icon:"run"};
};
S.travel=function(){
  var back=rect(0,0,W,H,"#E9EEF1")+rect(0,150,W,86,"#DDE3E6")
    +'<defs><clipPath id="ssTravelWin"><rect x="150" y="44" width="222" height="94" rx="10"/></clipPath></defs>'
    +'<g clip-path="url(#ssTravelWin)">'+rect(150,44,222,94,"#D8EAEE")+rect(150,114,222,24,"#C9D4CF")
    +'<path d="M150 126 h222" stroke="#F3F1E6" stroke-width="2" stroke-dasharray="14 10"/>'
    +'<g transform="translate(262 80)"><path d="M-40 4 h70 q12 0 12 -4 q0 -4 -12 -4 h-70z" fill="#FFFFFF"/><path d="M-6 -2 l-14 -18 h10 l22 18z M-6 6 l-14 16 h10 l22 -16z M-38 0 l-8 -12 h7 l9 12z" fill="#C3CDD2"/></g></g>'
    +rect(150,44,222,94,"none",10,' stroke="#B7C0C2" stroke-width="5"')
    +'<path d="M226 0 v8 M330 0 v8" stroke="#8C9396" stroke-width="1.6"/>'+rect(206,8,144,28,"#3A3F45",5)+text(232,27,11,"#E6C67A","出发")
    +'<path d="M254 18 h38 M302 18 h36 M254 27 h30 M302 27 h36" stroke="#9FC5B0" stroke-width="2.2" stroke-linecap="round"/>';
  var front=counter(184,"#9EA9AE","#BCC6CA")
    +rect(250,132,46,52,"#D9675C",8)+rect(262,124,22,10,"none",4,' stroke="#B9524A" stroke-width="3"')+'<path d="M256 150 h34" stroke="#B9524A" stroke-width="2"/>'
    +'<circle cx="258" cy="186" r="3.5" fill="#5C6670"/><circle cx="288" cy="186" r="3.5" fill="#5C6670"/>';
  return {back:back,front:front,icon:"plane"};
};

var ICONS={
  school:'<path d="M3 9l9-5 9 5-9 5z"/><path d="M7 11v5c3 2 7 2 10 0v-5"/>',
  cup:'<path d="M4 9h13v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5z"/><path d="M17 11h1.5a2.5 2.5 0 0 1 0 5H17"/>',
  bowl:'<path d="M3 11h18a9 9 0 0 1-18 0z"/><path d="M14 4l5 5M17 3l3 4"/>',
  books:'<rect x="4" y="4" width="4" height="16" rx="1"/><rect x="9" y="4" width="4" height="16" rx="1"/><path d="M14.5 5.5l3.8-1 3 14.6-3.8 1z"/>',
  home:'<path d="M4 11l8-7 8 7"/><path d="M6 10v10h12V10"/><path d="M10 20v-5h4v5"/>',
  street:'<path d="M4 20V8l5-3v15M9 20V5l7 3v12M16 20v-9l4 2v7"/>',
  bag:'<path d="M5 8h14l-1 12H6z"/><path d="M9 8a3 3 0 0 1 6 0"/>',
  briefcase:'<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5h6v2M3 13h18"/>',
  tree:'<path d="M12 21v-6"/><path d="M12 3l6 9H6z"/><path d="M12 8l7 8H5z"/>',
  run:'<circle cx="14" cy="4.5" r="1.8"/><path d="M8 21l3-6 3 2v4M6 12l4-3 4 1 3 3M11 15l1-5"/>',
  plane:'<path d="M3 13l18-7-4 14-5-5-4 3v-5z"/>'
};
function icon(name){
  return '<svg class="ss-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'+(ICONS[name]||ICONS.home)+'</svg>';
}
/* Layer and ambient-motion rules travel with the art (one lazy file). */
var CSS=".ss-layer{position:absolute;inset:0;width:100%;height:100%;display:block}.ss-back{z-index:0}.ss-front{z-index:2;pointer-events:none}"
  +".ss-icon{width:14px;height:14px;flex:0 0 14px}"
  +".ss-sway{animation:ssSway 4.2s ease-in-out infinite;transform-box:view-box}.ss-steam{opacity:0;animation:ssSteam 3s ease-in-out infinite}.ss-glow{animation:ssGlow 3.6s ease-in-out infinite}"
  +"@keyframes ssSway{0%,100%{transform:rotate(-2deg)}50%{transform:rotate(2deg)}}"
  +"@keyframes ssSteam{0%{opacity:0;transform:translateY(5px)}35%{opacity:.7}100%{opacity:0;transform:translateY(-10px)}}"
  +"@keyframes ssGlow{0%,100%{opacity:.6}50%{opacity:.9}}"
  +"@media (prefers-reduced-motion:reduce){.ss-sway,.ss-steam,.ss-glow{animation:none!important}.ss-steam{opacity:.45}}";
function ensureStyle(){
  if(!global.document||document.getElementById("hsk-scene-settings-css"))return;
  var el=document.createElement("style");el.id="hsk-scene-settings-css";el.textContent=CSS;
  (document.head||document.documentElement).appendChild(el);
}
function render(id){
  ensureStyle();
  var f=S[id]||S.home,o=f();
  return {id:S[id]?id:"home",back:layer("ss-back",o.back),front:layer("ss-front",o.front),icon:icon(o.icon)};
}
global.HSKSceneSettings={version:"1.0.0",ids:Object.keys(S),render:render};
})(window);
