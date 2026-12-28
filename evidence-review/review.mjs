export const ratings = ['unreviewed','supported','needs-evidence'];
export function validateReview(input){
  const result={};
  for(const key of ['prompt','claim','evidence','nextStep']){
    if(typeof input?.[key] !== 'string') throw new Error(key+' must be text');
    result[key]=input[key].trim();
    if(result[key].length>1000) throw new Error(key+' must be at most 1000 characters');
  }
  if(!result.prompt || !result.claim) throw new Error('Prompt and claim are required');
  if(!ratings.includes(input.rating)) throw new Error('Invalid review status');
  if(input.rating==='supported' && !result.evidence) throw new Error('A supported claim needs evidence');
  return {...result,rating:input.rating};
}
export function summarize(rows){
  return {total:rows.length,supported:rows.filter(x=>x.rating==='supported').length,needsEvidence:rows.filter(x=>x.rating==='needs-evidence').length,unreviewed:rows.filter(x=>x.rating==='unreviewed').length};
}