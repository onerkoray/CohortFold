// Offline page builder. Only the local catalogue and templates are read.
import {config, regions, render, esc} from './kit/kit.mjs';
import {readFileSync,writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
process.chdir(fileURLToPath(new URL('..',import.meta.url)));
const read = f=>readFileSync(f,'utf8');
const save=(path,body)=>{
  if (process.argv.includes('--check')) {
    if(read(path)!==body) throw Error(path+' is out of date');
  } else writeFileSync(path,body);
};
const root=config('web'), gh='https://github.com/'+root.repo;
const author={'@type':'Person',name:'Koray Öner',url:'https://korayoner.dev/'};
const pages=[
  ['index.html','Overview',root.title,root.description],
  ['guide.html','Guide','CohortFold Studio guide | Explore a synthetic release','Follow a synthetic project from a customer and order graph to the Pareto frontier. Compare release histories and check the source archive offline.'],
  ['trust.html','Trust','CohortFold trust model | Local processing and evidence','Learn which privacy checks run in the browser, what signatures establish, how the vault handles pseudonyms, and where release decisions need human review.']
];
for (const [file,label,title,description] of pages){
  const url=root.url+(file==='index.html'?'':file);
  const {head,brand,foot}=regions({...root,title,description});
  const app={'@type':'SoftwareApplication','@id':root.url+'#software',name:root.name,url:root.url,
    operatingSystem:'Cross-platform',applicationCategory:'DeveloperApplication',
    softwareVersion:read('VERSION').trim(),license:root.url+'LICENSE.txt',
    author, description:root.description, image:root.url+'og.png',sameAs:gh};
  const data={'@context':'https://schema.org','@graph':[
    {'@type':'WebPage','@id':url+'#page',url,name:title,description,inLanguage:'en',about:{'@id':app['@id']}},
    app, {'@type':'SoftwareSourceCode',name:'CohortFold',codeRepository:gh,programmingLanguage:['Rust','Python','JavaScript'],targetProduct:{'@id':app['@id']},license:app.license}
  ]};
  const nav=pages.map(([f,l])=>`<a href="${f}"${file===f?' aria-current="page"':''}>${l}</a>`).join('');
  const meta=head.replace('rel="canonical" href="'+root.url+'"','rel="canonical" href="'+url+'"')
                 .replace('property="og:url" content="'+root.url+'"','property="og:url" content="'+url+'"');
  const html=`<!doctype html>
<html lang="en"><head>
<!-- kd:head -->
${meta}
<!-- /kd:head -->
<meta name="referrer" content="no-referrer">
<meta name="twitter:title" content="${esc(title)}">
<meta name="twitter:description" content="${esc(description)}">
<meta name="twitter:image" content="${root.url}og.png">
<meta name="twitter:image:alt" content="CohortFold · Privacy across data releases">
<script type="application/ld+json">${JSON.stringify(data).replaceAll('<','\\u003c')}</script>
<link rel="stylesheet" href="site.css">
<script src="site.js" defer></script>
</head><body>
<a class="skip" href="#main">Skip to content</a>
<header class="bar"><div class="identity">
<!-- kd:brand -->
${brand}
<!-- /kd:brand -->
<span class="byline">by <a rel="author noreferrer" href="${author.url}">${esc(author.name)}</a></span>
</div>
<nav aria-label="Main">${nav}</nav>
<div class="tools"><button type="button" id="theme" aria-label="Switch theme" hidden><svg width="18" height="18" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="7.5" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M10 2.5a7.5 7.5 0 0 0 0 15Z" fill="currentColor"/></svg></button>
<a class="github" aria-label="Source on GitHub" href="${gh}"><svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M9 21v-4c-4 1-4-2-6-2m12 6v-3a4 4 0 0 0-1-3c4-.5 7-2 7-7a5 5 0 0 0-1.5-3A5 5 0 0 0 19 2l-4 2a14 14 0 0 0-6 0L5 2a5 5 0 0 0-.5 3A5 5 0 0 0 3 8c0 5 3 6.5 7 7a4 4 0 0 0-1 3"/></svg></a>
<a class="launch" href="studio.html">Studio <svg aria-hidden="true" width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="M3 13L13 3M4 3h9v9"/></svg></a></div></header>
<main id="main">${read('scripts/pages/'+file)}</main>
<!-- kd:foot -->
${foot}
<!-- /kd:foot -->
</body></html>
`;
  save('web/'+file,html);
}
for (const [f,v] of Object.entries(render('web'))) save('web/'+f,v);
save('web/studio.html', read('engine/dist/studio/ZeroLeak-Studio.html'));

// Keep the original notice files intact and serve readable copies on static hosts.
for (const file of ['LICENSE','NOTICE']) save('web/'+file+'.txt',read('web/'+file));
