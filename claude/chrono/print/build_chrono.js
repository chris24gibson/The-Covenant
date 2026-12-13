// build_chrono.js PLAN.json OUT.docx : the chronological Fireside Bible as one DOCX, 7x10, two columns, no notes.
// Reads each book's BOOK.print.json (prep.py BOOK 0 0) from the work folder. Each part opens on a new page with
// its title across the page; each passage opens with a heading naming its book and verses. Hidden white marks
// ("PT<n>" for a part, "BK<k>" for the k-th passage, and each chapter's number) let mkvol_chrono.py set the
// running heads; frontmatter_chrono.py strips them.
const fs=require('fs');
const {Document,Packer,Paragraph,TextRun,Header,AlignmentType,SectionType,TabStopType,BorderStyle,LineRuleType}=require('docx');
const PLAN=JSON.parse(fs.readFileSync(process.argv[2],'utf8')), OUT=process.argv[3];
const WORK=process.env.WORK||'/home/claude/print';
const GOLD='9B7B52',BROWN='5C3A1E',DARK='2C1A0E',BODY='1A1A1A', F='Georgia';
const SZ=+(process.env.SZ||17), LEAD=+(process.env.LEAD||184), CHA=+(process.env.CHA||60);
const VSZ=+(process.env.VSZ||11), HSZ=+(process.env.HSZ||13), CSZ=+(process.env.CSZ||34);
const PSZ=+(process.env.PSZ||21);   // passage heading (half-points)
const PW=10080,PH=14400, MI=1260, MO=720, MT=+(process.env.MT||800), MB=+(process.env.MB||720);
const run=(t,o={})=>new TextRun({text:t,font:F,size:SZ,color:BODY,...o});
const hide=(t)=>new TextRun({text:t,font:F,size:2,color:'FFFFFF'});
const cache={};
const book=(b)=>cache[b]||(cache[b]=JSON.parse(fs.readFileSync(`${WORK}/${b}.print.json`,'utf8')));
// A chapter's blocks grouped into sections (a new section at each heading), each with its first verse.
function sections(D,c){
  const out=[];
  for(const b of D[String(c)].blocks){
    if(b.heading||!out.length) out.push({v:null,blocks:[]});
    const s=out[out.length-1]; s.blocks.push(b);
    if(s.v===null) for(const [v] of b.segs) if(v){ s.v=v; break; }
  }
  // a section with no verse at all goes with the section before it
  // (an opening one, such as the Greek addition before Esther 1:1, with the section after it)
  for(let i=out.length-1;i>0;i--) if(out[i].v===null){ out[i-1].blocks.push(...out[i].blocks); out.splice(i,1); }
  if(out.length>1&&out[0].v===null){ out[1].blocks.unshift(...out[0].blocks); out.shift(); }
  return out;
}
const ORD=['One','Two','Three','Four','Five','Six','Seven','Eight','Nine','Ten','Eleven','Twelve','Thirteen','Fourteen',
  'Fifteen','Sixteen','Seventeen','Eighteen','Nineteen','Twenty','Twenty-One','Twenty-Two','Twenty-Three','Twenty-Four','Twenty-Five','Twenty-Six'];
let K=0; const used={}; const sectionsOut=[];
const hdr=()=>new Header({children:[new Paragraph({border:{bottom:{style:BorderStyle.SINGLE,size:4,color:GOLD,space:3}},spacing:{after:0},
  children:[new TextRun({text:'HEADMARK',font:F,size:15,color:'FFFFFF'})]})]});
const page={size:{width:PW,height:PH},margin:{top:MT,bottom:MB,left:MI,right:MO,header:500,footer:400}};
PLAN.parts.forEach((part,pi)=>{
  const title=[
    new Paragraph({alignment:AlignmentType.CENTER,keepNext:true,spacing:{before:120,after:60},
      children:[hide('PT'+pi),new TextRun({text:('Part '+ORD[pi]).toUpperCase(),font:F,size:15,bold:true,color:GOLD,characterSpacing:40})]}),
    new Paragraph({alignment:AlignmentType.CENTER,keepNext:true,spacing:{before:0,after:80},
      children:[new TextRun({text:part.title.toUpperCase(),font:F,size:34,bold:true,color:DARK,characterSpacing:30})]}),
    new Paragraph({alignment:AlignmentType.CENTER,keepNext:true,spacing:{before:0,after:220},
      border:{bottom:{style:BorderStyle.SINGLE,size:6,color:GOLD,space:6}},
      children:[new TextRun({text:'The Fireside Bible',font:F,size:16,italics:true,color:BROWN})]})];
  const body=[];
  part.passages.forEach((ps,qi)=>{
    const D=book(ps.book); const k=K++;
    body.push(new Paragraph({alignment:AlignmentType.CENTER,keepNext:true,keepLines:true,
      spacing:{before:qi===0?0:260,after:90},
      children:[hide('BK'+k),new TextRun({text:ps.label.toUpperCase(),font:F,size:PSZ,bold:true,color:DARK,characterSpacing:24})]}));
    for(const ch of ps.chapters){
      const c=ch.c; let first=true;
      body.push(new Paragraph({style:'ChapRef',keepNext:true,spacing:{before:0,after:0,line:20,lineRule:LineRuleType.EXACT},children:[hide(String(c))]}));
      for(const s of sections(D,c)){
        if(s.v<ch.a||s.v>ch.b) continue;
        const key=ps.book+' '+c+':'+s.v; if(used[key]) throw new Error('twice: '+key); used[key]=1;
        for(const b of s.blocks){
          if(b.heading){
            const t=b.heading.replace(/\s*·.*$/,'');
            const top=first&&ch===ps.chapters[0];
            body.push(new Paragraph({keepNext:true,spacing:{before:top?40:(first?300:120),after:first&&ch.opens?CHA:30},
              children:[new TextRun({text:t.toUpperCase(),font:F,size:HSZ,bold:true,color:BROWN,characterSpacing:10})]}));
          }
          const runs=[]; let ital=false;
          const txt=(t)=>{ t.split('*').forEach((p,j)=>{ if(j>0) ital=!ital; if(p) runs.push(run(p,ital?{italics:true}:{})); }); };
          b.segs.forEach(([v,t],i)=>{
            if(first&&i===0&&ch.opens){
              runs.push(new TextRun({text:String(c),style:'ChapNum',font:F,size:CSZ,bold:true,color:GOLD})); runs.push(new TextRun({text:' ',font:F,size:CSZ}));
            } else if(v){
              runs.push(new TextRun({text:String(v),font:F,size:VSZ,bold:true,color:GOLD,superScript:true})); runs.push(run(' '));
            }
            txt(t+(i<b.segs.length-1?' ':''));
          });
          first=false;
          if(b.kind==='poetry') body.push(new Paragraph({spacing:{before:0,after:0,line:LEAD,lineRule:LineRuleType.EXACT},indent:{left:360,hanging:240},children:runs}));
          else body.push(new Paragraph({alignment:AlignmentType.JUSTIFIED,spacing:{before:0,after:0,line:LEAD,lineRule:LineRuleType.EXACT},indent:{firstLine:200},children:runs}));
        }
      }
    }
  });
  const hd=pi===0?{headers:{default:hdr(),even:hdr()}}:{};
  sectionsOut.push({properties:{page,...(pi===0?{}:{type:SectionType.NEXT_PAGE}),column:{count:1}},...hd,children:title});
  sectionsOut.push({properties:{page,type:SectionType.CONTINUOUS,column:{count:2,space:300}},children:body});
});
const doc=new Document({evenAndOddHeaderAndFooters:true,
  styles:{characterStyles:[{id:'ChapNum',name:'ChapNum',run:{font:F,size:CSZ,bold:true,color:GOLD}}],
          paragraphStyles:[{id:'ChapRef',name:'ChapRef',run:{size:2,color:'FFFFFF',font:F},paragraph:{spacing:{before:0,after:0,line:20,lineRule:LineRuleType.EXACT}}}]},
  sections:sectionsOut});
Packer.toBuffer(doc).then(b=>{fs.writeFileSync(OUT,b);console.log('parts',PLAN.parts.length,'passages',K,'sections',Object.keys(used).length);});
