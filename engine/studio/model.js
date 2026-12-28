/* Conservative Studio editing profile; Rust remains the contract/policy authority. */
"use strict";
const EDIT_LIMITS=Object.freeze({tables:24,columns:48,relations:64,history:32});
const TYPES=["text","integer","boolean","date","decimal"];
const SENS=["public","direct_identifier","quasi_identifier","secret","unknown"];
const RULES=["keep","drop","redact","pseudonymize","bucket"];
const clone=x=>structuredClone(x);
const okID=s=>typeof s==="string"&&/^[A-Za-z_][A-Za-z0-9_]{0,63}$/.test(s)&&!["__proto__","constructor","prototype"].includes(s);
const modelError=(condition,code)=>{if(!condition)throw new Error(code)};
const own=(o,k)=>Object.hasOwn(o,k);
function assertEditorShape(c,p){
 modelError(c&&c.tables&&c.relations&&p&&p.rules,"invalid_document");
 const tables=Object.keys(c.tables),relations=Object.keys(c.relations);
 modelError(tables.length>=1&&tables.length<=EDIT_LIMITS.tables&&relations.length<=EDIT_LIMITS.relations,"studio_graph_limit");
 modelError(okID(c.dataset_id)&&okID(p.policy_id)&&okID(p.release_id),"studio_identifier");
 for(const t of tables){
   modelError(okID(t),"studio_identifier");const table=c.tables[t],cols=Object.keys(table.columns);
   modelError(cols.length>=1&&cols.length<=EDIT_LIMITS.columns&&cols.every(okID),"studio_column_limit_or_identifier");
 }
 modelError(relations.every(okID),"studio_identifier");
}
function graphCycle(c){
 const marks=new Map(),stack=[];
 const adj=new Map(Object.keys(c.tables).map(t=>[t,[]]));
 for(const r of Object.values(c.relations)){if(adj.has(r.from_table)&&adj.has(r.to_table))adj.get(r.from_table).push(r.to_table)}
 function visit(n){const mark=marks.get(n);if(mark===1)return [...stack.slice(stack.indexOf(n)),n];if(mark===2)return null;marks.set(n,1);stack.push(n);
  for(const next of adj.get(n)){const path=visit(next);if(path)return path}stack.pop();marks.set(n,2);return null}
 for(const n of adj.keys()){const path=visit(n);if(path)return path}return null;
}
function graphLayout(c){
 const names=Object.keys(c.tables).sort(),cycle=graphCycle(c),ranks=new Map();
 if(!cycle){
   const parents=new Map(names.map(t=>[t,[]]));
   for(const r of Object.values(c.relations))if(parents.has(r.from_table)&&parents.has(r.to_table))parents.get(r.from_table).push(r.to_table);
   const rank=t=>{if(ranks.has(t))return ranks.get(t);const n=Math.max(0,...parents.get(t).map(p=>rank(p)+1));ranks.set(t,n);return n};
   names.forEach(rank);
 }else names.forEach((n,i)=>ranks.set(n,i%3));
 const levels=new Map(),positions={};
 for(const n of names){const r=ranks.get(n),i=levels.get(r)||0;positions[n]={x:42+r*320,y:92+i*175};levels.set(r,i+1)}
 return positions;
}
function coverage(c,p){const fields=Object.entries(c.tables).flatMap(([t,v])=>Object.keys(v.columns).map(col=>t+"."+col));return {fields:fields.length,mapped:fields.filter(f=>own(p.rules,f)).length,missing:fields.filter(f=>!own(p.rules,f))}}
function addTable(c,p,name,field,type){
 modelError(okID(name)&&okID(field)&&TYPES.includes(type),"invalid_identifier_or_type");modelError(!own(c.tables,name)&&Object.keys(c.tables).length<EDIT_LIMITS.tables,"table_exists_or_limit");
 c.tables[name]={columns:{[field]:{data_type:type,nullable:false,sensitivity:"unknown"}},primary_key:[field]};delete p.rules[name+"."+field];
}
function removeTable(c,p,name){
 modelError(own(c.tables,name)&&Object.keys(c.tables).length>1,"cannot_remove_last_table");
 delete c.tables[name];for(const k of Object.keys(p.rules))if(k.startsWith(name+"."))delete p.rules[k];
 for(const [id,r] of Object.entries(c.relations))if(r.from_table===name||r.to_table===name)delete c.relations[id];
}
function setColumn(c,p,t,name,meta,primary,rule){
 modelError(own(c.tables,t)&&okID(name)&&TYPES.includes(meta.data_type)&&SENS.includes(meta.sensitivity)&&typeof meta.nullable==="boolean","invalid_column");
 const table=c.tables[t];modelError(own(table.columns,name)||Object.keys(table.columns).length<EDIT_LIMITS.columns,"column_limit");
 modelError(!primary||!meta.nullable,"primary_key_not_nullable");
 if(rule){
   modelError(RULES.includes(rule.kind),"invalid_rule");
   if(rule.kind==="bucket")modelError(Number.isSafeInteger(rule.width)&&rule.width>=2,"invalid_bucket_width");
   if(rule.kind==="pseudonymize")modelError(okID(rule.namespace),"invalid_namespace");
 }
 table.columns[name]=meta;
 if(primary&&!table.primary_key.includes(name))table.primary_key.push(name);
 if(!primary)table.primary_key=table.primary_key.filter(n=>n!==name);
 if(rule)p.rules[t+"."+name]=rule;else delete p.rules[t+"."+name];
}
function removeColumn(c,p,t,n){
 const table=c.tables[t];modelError(table&&own(table.columns,n)&&Object.keys(table.columns).length>1,"cannot_remove_last_column");
 delete table.columns[n];table.primary_key=table.primary_key.filter(x=>x!==n);delete p.rules[t+"."+n];
 for(const [id,r] of Object.entries(c.relations))if((r.from_table===t&&r.from_columns.includes(n))||(r.to_table===t&&r.to_columns.includes(n)))delete c.relations[id];
}
function setRelation(c,id,from,to,columns,replace=false){
 modelError(okID(id)&&own(c.tables,from)&&own(c.tables,to)&&from!==to,"invalid_relation");
 modelError((replace&&own(c.relations,id))||(!own(c.relations,id)&&Object.keys(c.relations).length<EDIT_LIMITS.relations),"relation_exists_or_limit");
 const pk=c.tables[to].primary_key;
 modelError(pk.length>0&&columns.length===pk.length&&new Set(columns).size===columns.length,"invalid_key_mapping");
 for(let i=0;i<pk.length;i++)modelError(own(c.tables[from].columns,columns[i])&&c.tables[from].columns[columns[i]].data_type===c.tables[to].columns[pk[i]]?.data_type,"relation_type_mismatch");
 const previous=c.relations[id];c.relations[id]={from_table:from,from_columns:[...columns],to_table:to,to_columns:[...pk]};
 if(graphCycle(c)){if(previous)c.relations[id]=previous;else delete c.relations[id];throw new Error("cycle_rejected")}
}
function compatibleDemo(c,p,demoC,demoP){
 // Stable structural equality independent of key order, not cryptographic validation.
 const canonical=x=>Array.isArray(x)?x.map(canonical):x&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])])):x;
 const a=clone(p.rules),b=clone(demoP.rules);delete a["customers.age"];delete b["customers.age"];
 return JSON.stringify(canonical(c))===JSON.stringify(canonical(demoC))&&JSON.stringify(canonical(a))===JSON.stringify(canonical(b));
}
