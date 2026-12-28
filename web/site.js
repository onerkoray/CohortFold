"use strict";
// The only persistent choice is the theme. Storage may be disabled.
const el = id => document.getElementById(id);
const theme = el("theme");
const system = matchMedia("(prefers-color-scheme: dark)");
let choice;
try { choice = localStorage.getItem("theme"); } catch {}
function paint(){
  const mode = ["light","dark"].includes(choice) ? choice : (system.matches ? "dark" : "light");
  document.documentElement.dataset.theme = mode;
  theme.title = "Switch to "+(mode === "dark" ? "light" : "dark")+" theme";
  theme.setAttribute("aria-label",theme.title);
}
paint();
theme.hidden = false;
system.onchange = paint;
theme.onclick = () => {
  choice = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  try { localStorage.setItem("theme",choice); } catch {}
  paint();
};
const family = document.querySelector(".kd-family");
document.addEventListener("keydown",e=>{
  if(e.key==="Escape" && family.open){family.open=false;family.querySelector("summary").focus();}
});
document.addEventListener("click",e=>{if(!family.contains(e.target))family.open=false;});
if(el("wave")){
  el("wave").hidden=false;
  // Single, combined and linkage-only counts on the fixed synthetic cohort.
  const series = [[0, 0, 0], [4, 14, 10], [2, 29, 23], [6, 49, 41]];
  const buttons=Array.from(el("wave").querySelectorAll("button"));
  const svg=el("plot");
  function draw(i){
    const [now,all,linked]=series[i];
    buttons.forEach((b,k)=>b.setAttribute("aria-pressed",String(i===k)));
    el("combined").textContent=all;
    el("single").textContent=now;
    el("summary").textContent = i === 0
      ? "No group is smaller than five in the first release. Select another release to compare linked groups."
      : "Of the "+all+" members in small groups, "+linked+" were in groups of five or more in each individual release up to this point.";
    svg.querySelector(".cursor").setAttribute("x1",48+132*i);
    svg.querySelector(".cursor").setAttribute("x2",48+132*i);
    svg.querySelectorAll("circle").forEach((node,j)=>{
      node.setAttribute("r",j%4===i?6.5:4.5);
      node.classList.toggle("highlight",j%4===i);
    });
  }
  buttons.forEach((b,i)=>b.onclick=()=>draw(i));
  draw(3);
}
