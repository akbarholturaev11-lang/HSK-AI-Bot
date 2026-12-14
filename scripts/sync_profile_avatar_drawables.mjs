import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const repo = new URL("../", import.meta.url);
const read = path => readFileSync(new URL(path, repo), "utf8");
const web = read("app/static/course-v3.html");
const moods = { panda_cheer: "celebrate", panda_streak: "proud", panda_worried: "wrong", panda_idle: "idle" };
for (const [key, mood] of Object.entries(moods)) {
  if (key !== "panda_idle" && !web.includes(key + ':"' + mood + '"')) {
    throw new Error("Web avatar mood drift: " + key);
  }
}
const context = vm.createContext({ window: {} });
vm.runInContext(read("app/static/assets/characters/hsk-character-pack.js"), context);
const css = read("app/static/assets/characters/hsk-character-pack.css");
const opacity = name => {
  const match = css.match(new RegExp("\\." + name + "\\{opacity:([.\\d]+)"));
  return match ? Number(match[1]) : 1;
};
const attr = (obj) => Object.entries(obj).map(([k,v]) => 'android:' + k + '="' + v + '"').join(" ");
const num = x => Number(x);
function ellipse(a) {
  const x=num(a.cx),y=num(a.cy),rx=num(a.rx??a.r),ry=num(a.ry??a.r);
  if (!(rx>0&&ry>0)) throw new Error("Invalid ellipse");
  return 'M'+(x-rx)+','+y+' A'+rx+','+ry+' 0,1 0 '+(x+rx)+','+y+
    ' A'+rx+','+ry+' 0,1 0 '+(x-rx)+','+y+' Z';
}
function transform(t) {
  const match=t.match(/^(rotate|translate)\((-?[\d.]+)(?:\s+(-?[\d.]+))?(?:\s+(-?[\d.]+))?\)$/);
  if (!match) throw new Error("Unsupported SVG transform: " + t);
  const [,op,x,y,z]=match;
  return op==="rotate"?{rotation:x,pivotX:y??0,pivotY:z??0}:{translateX:x,translateY:y??0};
}
function drawable(svg) {
  const size={width:"100dp",height:"110dp",viewportWidth:100,viewportHeight:110};
  if (!svg.includes('viewBox="0 0 100 110"')) throw new Error("Unexpected panda viewport");
  const rows=['<?xml version="1.0" encoding="utf-8"?>','<!-- Generated from the HSK AI web character pack. Run scripts/sync_profile_avatar_drawables.mjs. -->','<vector xmlns:android="http://schemas.android.com/apk/res/android" '+attr(size)+'>'];
  // In the four supported panda moods, SVG groups are structural only.
  for (const [full,name,raw] of svg.matchAll(/<(\w+)\b([^>]*)>/g)) {
    if (name==="svg"||name==="g") continue;
    if (!["path","circle","ellipse"].includes(name)) throw new Error("Unsupported SVG element: " + full);
    const a=Object.fromEntries(Array.from(raw.matchAll(/([\w-]+)="([^"]*)"/g),m=>[m[1],m[2]]));
    const alpha=a.class?opacity(a.class):1;
    const path={pathData:a.d??ellipse(a)};
    if (a.fill!=="none") { path.fillColor=a.fill??"#000000";if(alpha!==1)path.fillAlpha=alpha; }
    if (a.stroke) {
      path.strokeColor=a.stroke;path.strokeWidth=a["stroke-width"]??1;
      if (a["stroke-linecap"])path.strokeLineCap=a["stroke-linecap"];
      if (a["stroke-linejoin"])path.strokeLineJoin=a["stroke-linejoin"];
      if (alpha!==1)path.strokeAlpha=alpha;
    }
    if (a.transform) rows.push("    <group "+attr(transform(a.transform))+">");
    rows.push((a.transform?"        ":"    ")+"<path "+attr(path)+" />");
    if (a.transform) rows.push("    </group>");
  }
  return rows.concat("</vector>","").join("\n");
}
for (const [key,mood] of Object.entries(moods)) {
  const file=new URL("android/app/src/main/res/drawable/profile_avatar_"+key+".xml",repo);
  const wanted=drawable(context.window.HSKCharacters.render("panda",mood));
  if (process.argv.includes("--check")) {
    if (readFileSync(fileURLToPath(file),"utf8")!==wanted) throw new Error("Outdated artwork: "+file.pathname);
  } else writeFileSync(file,wanted);
}
