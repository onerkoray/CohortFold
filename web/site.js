"use strict";
// The only persistent choice is the theme. Storage may be disabled.
const el = id => document.getElementById(id);
function setupSite(){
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
}

// Fixed intersection of Studio's four synthetic releases, in stable member order.
// Keep the model independent of the DOM so the offline checks can compare it with Studio.
function cohortModel(){
  const widths=[12,9,15,8];
  const bands=Array.from({length:108},(_,i)=>{
    const id=i+12; // 120 rows per release, shifted by four each time
    return widths.map((width,j)=>{
      const age=20+(id*37+17)%60+j*2*(1+id%3);
      return Math.floor(age/width)*width;
    });
  });
  const members=bands.map(row=>row.map((low,j)=>{
    const history=row.slice(0,j+1);
    const single=bands.filter(other=>other[j]===low).length;
    const linked=bands.filter(other=>history.every((v,n)=>other[n]===v)).length;
    return {band:low+"–"+(low+widths[j]-1),single,linked};
  }));
  function classify(row,j,k){
    if(row[j].linked>=k) return "regular";
    return row.slice(0,j+1).some(v=>v.single<k) ? "alone" : "linked";
  }
  function series(k){
    return widths.map((_,j)=>[
      members.filter(row=>row[j].single<k).length,
      members.filter(row=>row[j].linked<k).length,
      members.filter(row=>classify(row,j,k)==="linked").length
    ]);
  }
  return {members,classify,series};
}

function setupHistory(){
  const {members,classify,series}=cohortModel();
  const buttons=Array.from(el("wave").querySelectorAll("button"));
  const svg=el("plot"), cutoff=el("cutoff"), play=el("play"), grid=el("members");
  const number=i=>String(i+1).padStart(3,"0");
  const status={linked:"small only after linking",alone:"small in at least one release",regular:"at or above the threshold"};
  let current=3, selected=0, timer=null;
  const dots=members.map((_,i)=>{
    const dot=document.createElement("button");
    dot.type="button";
    dot.onclick=()=>{stop(); inspect(i);};
    grid.append(dot);
    return dot;
  });
  const steps=buttons.map((_,j)=>{
    const tr=el("steps").insertRow();
    const th=document.createElement("th"), btn=document.createElement("button");
    th.scope="row";
    btn.textContent="R"+(j+1);
    btn.setAttribute("aria-label",btn.textContent+" — show this release on the map");
    btn.onclick=()=>select(j);
    th.append(btn);
    tr.append(th);
    for(let n=0;n<3;n++)tr.insertCell();
    return tr;
  });

  function inspect(i){
    selected=i;
    const row=members[i], k=Number(cutoff.value);
    dots.forEach((dot,n)=>{
      dot.tabIndex=n===i?0:-1;
      dot.setAttribute("aria-pressed",String(n===i));
    });
    el("member").textContent="Member "+number(i);
    el("context").textContent="Release "+(current+1)+" · size < "+k;
    row.forEach(({band,single,linked},j)=>{
      const tr=steps[j];
      tr.querySelector("button").setAttribute("aria-pressed",String(j===current));
      tr.classList.toggle("active",j===current);
      tr.cells[1].textContent=band;
      tr.cells[2].textContent=single;
      tr.cells[3].textContent=linked;
      tr.cells[3].classList.toggle("small",linked<k);
    });
    const {single,linked}=row[current];
    el("insight").textContent="Member "+number(i)+" · R"+(current+1)+": "+single+" in this age band, "+
      linked+" matching the full history. "+({
        linked:"Only linking brings the group below "+k+".",
        alone:"An individual release already falls below "+k+".",
        regular:"The linked group still meets the threshold of "+k+"."
      })[classify(row,current,k)];
  }

  function plot(data){
    const peak=Math.max(...data.map(d=>d[1]));
    const step=[1,2,5,10,15,20,25].find(v=>v*5>=peak);
    const axisY=value=>178-value*30/step;
    svg.querySelectorAll("text").forEach((label,n)=>label.textContent=n*step);
    const description=[];
    for(const [m,color] of ["orange","blue"].entries()){
      const group=svg.querySelector("."+color);
      const points=data.map((point,j)=>[48+132*j,axisY(point[m])]);
      const path=points.map(p=>p.join(",")).join(" ");
      group.querySelector("polyline").setAttribute("points",path);
      if(m===1)el("area").setAttribute("points",path+" 444,178 48,178");
      group.querySelectorAll("circle").forEach((node,j)=>{
        node.setAttribute("cy",points[j][1]);
        node.setAttribute("r",j===current?6.5:4.5);
        node.classList.toggle("highlight",j===current);
      });
      description.push((m?"Linked":"Single")+": "+data.map(d=>d[m]).join(", ")+".");
    }
    svg.setAttribute("aria-label",el("caption").textContent+". Releases 1 to 4. "+description.join(" "));
    const cursor=svg.querySelector(".cursor");
    for(const attr of ["x1","x2"])cursor.setAttribute(attr,48+132*current);
  }

  function draw(j){
    current=j;
    const k=Number(cutoff.value), data=series(k);
    const [single,total,only]=data[j];
    el("limit-copy").textContent=k;
    el("last-single").textContent=data[3][0];
    el("last-linked").textContent=data[3][1];
    buttons.forEach((btn,n)=>btn.setAttribute("aria-pressed",String(j===n)));
    el("combined").textContent=total;
    el("single").textContent=single;
    el("caption").textContent="Members in groups smaller than "+k;
    el("summary").textContent="Release "+(j+1)+" · "+total+" linked vs. "+single+" in this release. "+
      (j===0?"Select a later release to compare histories.":
       only===0?"Linking alone adds no members below "+k+".":
       only+(only===1?" member falls":" members fall")+" below "+k+" only after linking.");
    el("only").textContent=only;
    el("already").textContent=total-only;
    el("rest").textContent=members.length-total;
    dots.forEach((dot,i)=>{
      dot.className=classify(members[i],j,k);
      const group=members[i][j];
      dot.setAttribute("aria-label","Member "+number(i)+", "+status[dot.className]+
        ", single "+group.single+", linked "+group.linked);
    });
    plot(data);
    inspect(selected);
  }

  function stop(){
    clearInterval(timer);
    timer=null;
    play.dataset.running="false";
    play.title="Play release history";
    play.setAttribute("aria-label",play.title);
  }
  function select(j){stop();draw(j);}
  play.onclick=()=>{
    if(timer!==null){stop();return;}
    if(current===3)draw(0);
    play.dataset.running="true";
    play.title="Pause release history";
    play.setAttribute("aria-label",play.title);
    timer=setInterval(()=>{
      draw(current+1);
      if(current===3)stop();
    },2200);
  };
  window.addEventListener("pagehide",stop);
  document.addEventListener("visibilitychange",()=>{if(document.hidden)stop();});
  document.addEventListener("keydown",e=>{if(e.key==="Escape")stop();});
  cutoff.onchange=()=>select(current);
  buttons.forEach((btn,j)=>btn.onclick=()=>select(j));
  svg.onclick=e=>{
    const x=(e.clientX-svg.getBoundingClientRect().left)*476/svg.getBoundingClientRect().width;
    select(Math.max(0,Math.min(3,Math.round((x-48)/132))));
  };
  grid.onkeydown=e=>{
    const i=dots.indexOf(e.target);
    const cols=getComputedStyle(grid).gridTemplateColumns.split(" ").length;
    const next={ArrowLeft:i-1,ArrowRight:i+1,ArrowDown:i+cols,ArrowUp:i-cols,Home:0,End:dots.length-1}[e.key];
    if(!Number.isInteger(next)||i<0)return;
    e.preventDefault();
    stop();
    if(dots[next]){inspect(next);dots[next].focus();}
  };
  select(3);
  for(const id of ["transport","limit","cohort"])el(id).hidden=false;
}

if(typeof document!=="undefined"){
  setupSite();
  if(el("wave"))setupHistory();
} else if(typeof module!=="undefined"){
  module.exports=cohortModel;
}
