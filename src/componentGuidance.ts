import type { RuntimeFinding } from './backend';
export const componentIds=new Set(['vcrun2022','vcrun2013','vcrun2012','vcrun2010','d3dx9','d3dcompiler_43','d3dcompiler_47','xinput','cjkfonts']);
export function componentTarget(finding:Pick<RuntimeFinding,'component_id'>) {
 return componentIds.has(finding.component_id||'')?finding.component_id!:'';
}
export function componentCandidates(findings:RuntimeFinding[]) {
 const seen=new Set<string>();
 return findings.filter(finding=>{const id=componentTarget(finding);if(!id||seen.has(id))return false;seen.add(id);return true;});
}