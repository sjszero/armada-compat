// Scoped to the plugin: never restyle Steam menus, dialogs or other plugins.
export const styles = `
.armada-compat{--ac-bg:#15202e;--ac-surface:#1c2b3b;--ac-raised:#223548;--ac-line:#34485b;--ac-text:#edf4fc;--ac-muted:#b3c4d5;--ac-accent:#73decd;--ac-accent-bg:#173e3e;--ac-warning:#f3ce81;--ac-warning-bg:#352d20;color:var(--ac-text);font-size:13px;line-height:1.5;overflow-wrap:anywhere;display:flex;flex-direction:column;height:var(--ac-height,calc(100vh - 96px));min-height:180px;overflow:hidden;overflow:clip;background:var(--ac-bg);color-scheme:dark}
.armada-compat *{box-sizing:border-box}
.armada-compat .ac-icon{flex-shrink:0;display:inline-block;vertical-align:middle;pointer-events:none}
/* Steam/CEF can drop this stacked flex header between hover repaints; retain its own compositing layer. */
.armada-compat .ac-header{flex:0 0 auto;background:var(--ac-bg);border-bottom:1px solid var(--ac-line);z-index:3;transform:translateZ(0);padding:8px 12px 10px}
.armada-compat .ac-brand{display:flex;align-items:center;gap:9px;margin-bottom:10px;min-width:0}
.armada-compat .ac-brand-mark{display:flex;align-items:center;justify-content:center;width:32px;height:32px;border:1px solid #3c686a;border-radius:10px;background:var(--ac-accent-bg);color:var(--ac-accent)}
.armada-compat .ac-brand-name{font-size:13px;font-weight:750;letter-spacing:1px;line-height:1.2}
.armada-compat .ac-brand-caption{display:flex;align-items:center;gap:4px;color:var(--ac-muted);font-size:10px;margin-top:3px}
.armada-compat .ac-connection{width:5px;height:5px;border-radius:50%;background:var(--ac-muted)}
.armada-compat .ac-connection[data-ready=true]{background:var(--ac-accent)}
.armada-compat .ac-build{margin-left:auto;font-size:10px;white-space:nowrap;color:var(--ac-warning);border:1px solid #685734;background:#302a20;border-radius:5px;padding:2px 6px}
.armada-compat .ac-nav{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px;padding:4px;background:#101a26;border:1px solid #2b3c4f;border-radius:10px}
.armada-compat .ac-nav button{display:flex;align-items:center;justify-content:center;flex-direction:column;gap:3px;min-width:0!important;width:100%;padding:6px 2px!important;font-size:12px!important;font-weight:600;line-height:18px;min-height:49px!important;border:1px solid transparent!important;border-radius:7px!important;box-shadow:none!important;background:transparent;color:var(--ac-muted)}
.armada-compat .ac-nav button.ac-current{background:var(--ac-accent-bg);color:#a1f1e4;border-color:#3e706e!important}
.armada-compat .ac-shortcuts{display:flex;align-items:center;gap:4px;color:#9eb1c5;font-size:10px;white-space:nowrap;margin-left:auto}
.armada-compat kbd{font-family:inherit;font-size:9px;line-height:15px;min-width:18px;text-align:center;border:1px solid #52657a;border-radius:4px;color:#d3e1ef;background:#233245;padding:0 2px}
.armada-compat .ac-body{flex:1 1 0;min-height:0;overflow-y:auto;overflow-x:hidden;overscroll-behavior:contain;scroll-padding:12px 0;padding-bottom:18px;scrollbar-width:thin;scrollbar-color:#506579 transparent}
.armada-compat .ac-body::-webkit-scrollbar{width:3px}
.armada-compat .ac-body::-webkit-scrollbar-thumb{background:#506579;border-radius:3px}
.armada-compat .ac-page-intro{padding:17px 14px 13px}
.armada-compat .ac-page-heading{display:flex;align-items:center;gap:8px}
.armada-compat .ac-page-heading>.ac-icon{color:var(--ac-accent)}
.armada-compat .ac-page-intro h2{font-size:18px;line-height:1.35;font-weight:700;letter-spacing:.15px;margin:0}
.armada-compat .ac-page-intro p{font-size:12px;line-height:1.6;color:var(--ac-muted);margin:7px 0 0}
.armada-compat .ac-summary{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:10px}
.armada-compat .ac-badge{display:inline-flex;align-items:center;gap:4px;border:1px solid #496075;border-radius:5px;padding:2px 6px;font-size:10px;line-height:16px;color:#c7d8e9;background:#243548;max-width:100%;font-weight:500}
.armada-compat .ac-badge-success{color:#a1eddb;background:#183d37;border-color:#39675c}
.armada-compat .ac-badge-warning{color:var(--ac-warning);background:var(--ac-warning-bg);border-color:#6d5730}
.armada-compat .ac-section{margin:0 14px 17px;min-width:0}
.armada-compat .ac-section-heading{display:flex;align-items:center;gap:6px;margin:0 0 8px;color:#c2d3e4}
.armada-compat .ac-section-heading h3{font-size:12px;font-weight:650;letter-spacing:.4px;margin:0}
.armada-compat .ac-section>div:last-child{padding:0!important;margin:0!important;border:0!important}
.armada-compat .ac-card{background:var(--ac-surface);border:1px solid var(--ac-line);border-radius:10px;padding:12px;margin:0 0 9px;min-width:0}
.armada-compat .ac-card-heading{display:flex;align-items:flex-start;gap:7px;margin-bottom:5px}
.armada-compat .ac-card-heading>.ac-icon{color:var(--ac-muted);margin-top:1px}
.armada-compat .ac-card-title{font-size:13px;line-height:1.5;font-weight:650;color:var(--ac-text);min-width:0;flex:1}
.armada-compat .ac-card-heading>.ac-badge{flex-shrink:0}
.armada-compat .ac-card>.ac-note:last-child{margin-bottom:0}
.armada-compat .ac-warning{border-color:#766039;background:var(--ac-warning-bg)}
.armada-compat .ac-warning .ac-card-heading>.ac-icon{color:var(--ac-warning)}
.armada-compat .ac-success{border-color:#39675c;background:#193631}
.armada-compat .ac-success .ac-card-heading>.ac-icon{color:var(--ac-accent)}
.armada-compat .ac-note{color:var(--ac-muted);font-size:12px;line-height:1.6;white-space:pre-wrap;margin:5px 0 9px}
.armada-compat .ac-path{font-family:ui-monospace,monospace;font-size:11px;line-height:1.6;color:#c2d6ea;word-break:break-all;white-space:pre-wrap;padding:7px 8px;background:#121f2d;border:1px solid #304354;border-radius:6px;margin:6px 0}
.armada-compat .ac-action-row{margin:0 0 7px}
.armada-compat .ac-action-row>div{margin:0!important;padding:0!important}
.armada-compat button.ac-action{display:flex;align-items:center;justify-content:center;gap:7px;min-width:0!important;width:100%;min-height:39px!important;padding:9px 10px!important;font-size:12px!important;line-height:1.5!important;white-space:normal!important;border:1px solid #466079!important;border-radius:7px!important;background:#283e53;color:var(--ac-text);box-shadow:none!important;font-weight:550}
.armada-compat .ac-action>span{min-width:0}
.armada-compat button.ac-primary{background:var(--ac-accent);color:#0e302f;border-color:var(--ac-accent)!important;font-weight:700}
.armada-compat button.ac-ghost{background:transparent;color:#bdd0e3;border-color:#354c62!important}
.armada-compat button.ac-selected{background:var(--ac-accent-bg);color:#a1f1e4;border-color:#477b76!important}
.armada-compat button.ac-danger{background:#382c29;color:#f2c8ae;border-color:#805e49!important}
.armada-compat button.ac-action:disabled,.armada-compat button.ac-action.Disabled{opacity:.48;cursor:default}
.armada-compat button.ac-disclosure{justify-content:flex-start;text-align:left;background:transparent;border-color:#344b60!important}
.armada-compat .ac-disclosure>div{margin-bottom:8px}
.armada-compat .ac-disclosure button>.ac-icon:last-child{margin-left:auto;transition:transform .12s ease}
.armada-compat .ac-disclosure button[aria-expanded=true]>.ac-icon:last-child{transform:rotate(90deg)}
.armada-compat .ac-disclosure-content{padding:2px 1px 1px}
.armada-compat .ac-disclosure-content:empty{display:none}
.armada-compat .ac-field{background:var(--ac-surface);border:1px solid var(--ac-line);border-radius:9px;padding:10px 11px;margin:0 0 8px;min-width:0}
.armada-compat .ac-field>div{margin:0!important;padding:0!important}
.armada-compat .ac-field [role=combobox]{min-width:0;max-width:100%;font-size:12px;line-height:1.5;white-space:normal;word-break:break-word;border-radius:6px}
.armada-compat .ac-field .DialogDropDown_CurrentDisplay{white-space:normal!important;overflow:visible;word-break:break-word;line-height:1.5;font-size:12px;color:var(--ac-text)}
.armada-compat .ac-field [role=combobox]{background:#233a4f;border:1px solid #48627b;padding:8px 10px;min-height:38px}
.armada-compat .ac-field>div>div{min-width:0}
.armada-compat .ac-toggle{background:var(--ac-surface);border:1px solid var(--ac-line);border-radius:9px;padding:9px 10px;margin:8px 0}
.armada-compat .ac-toggle>div{padding:0!important}
.armada-compat .ac-stats{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin:0 0 10px}
.armada-compat .ac-stat{background:var(--ac-surface);border:1px solid var(--ac-line);border-radius:9px;padding:11px 10px;min-width:0}
.armada-compat .ac-stat strong{display:block;font-size:21px;font-weight:650;line-height:1.25;letter-spacing:-.4px;color:#e3f7f4;font-variant-numeric:tabular-nums;margin-bottom:5px}
.armada-compat .ac-stat small{font-size:12px;letter-spacing:0;font-weight:500;color:var(--ac-muted)}
.armada-compat .ac-stat span{display:block;font-size:10px;line-height:1.6;color:var(--ac-muted)}
.armada-compat .ac-meter-label{display:flex;justify-content:space-between;gap:8px;font-size:11px;color:var(--ac-muted);margin:6px 0}
.armada-compat progress{display:block;width:100%;height:6px;accent-color:var(--ac-accent);margin:7px 0 9px;appearance:none;border:0;border-radius:5px;background:#0f1b27;overflow:hidden}
.armada-compat progress::-webkit-progress-bar{background:#0f1b27;border-radius:5px}
.armada-compat progress::-webkit-progress-value{background:var(--ac-accent);border-radius:5px}
.armada-compat progress::-moz-progress-bar{background:var(--ac-accent);border-radius:5px}
.armada-compat .ac-result{margin:10px 14px}
.armada-compat .ac-section .ac-result{margin:9px 0}
.armada-compat .ac-item{background:var(--ac-surface);border:1px solid var(--ac-line);border-radius:10px;padding:11px;margin-bottom:9px}
.armada-compat .ac-item>.ac-card{border:0;background:transparent;padding:0;margin-bottom:8px}
.armada-compat .ac-item>.ac-action-row:last-child{margin-bottom:0}
.armada-compat .ac-item .ac-note{margin-bottom:7px}
.armada-compat .ac-kv{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding:7px 0;border-bottom:1px solid #334658;font-size:12px}
.armada-compat .ac-kv:last-child{border-bottom:0}
.armada-compat .ac-kv>span{color:var(--ac-muted)}
.armada-compat .ac-kv>strong{font-weight:550;text-align:right;min-width:0}
.armada-compat .ac-empty{text-align:center;padding:17px 13px;border:1px dashed #486178;border-radius:10px;background:#1a2939;margin:0 0 9px}
.armada-compat .ac-empty>.ac-icon{color:var(--ac-accent);margin-bottom:7px}
.armada-compat .ac-empty-title{font-size:13px;font-weight:650}
.armada-compat .ac-empty .ac-note{margin:6px 0 0}
.armada-compat .ac-loading{display:flex;gap:9px;align-items:flex-start;padding:12px;background:var(--ac-surface);border:1px solid var(--ac-line);border-radius:9px;margin-bottom:9px}
.armada-compat .ac-loading-dot{width:12px;height:12px;flex-shrink:0;margin:4px 2px;border:2px solid #4f6b7d;border-top-color:var(--ac-accent);border-radius:50%;animation:ac-turn 1s linear infinite}
.armada-compat .ac-loading .ac-note{margin:3px 0 0}
.armada-compat .ac-draft-bar{display:flex;align-items:flex-start;gap:8px;padding:10px 11px;border:1px solid #6d5730;border-radius:8px;background:var(--ac-warning-bg);color:var(--ac-warning);font-size:12px;margin:0 0 9px}
.armada-compat .ac-draft-bar>.ac-icon{margin-top:1px}
.armada-compat pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:11px;line-height:1.6;max-height:200px;overflow-y:auto;padding:8px;background:#121f2d;border-radius:6px;color:#c2d6ea}
/* Preserve a visible focus ring for both keyboard and Steam gamepad navigation. */
.armada-compat button:focus,.armada-compat [role=combobox]:focus,.armada-compat input:focus,.armada-compat button:focus-visible,.armada-compat [role=combobox]:focus-visible,.armada-compat input:focus-visible,.armada-compat button.gpfocus,.armada-compat [role=combobox].gpfocus{outline:2px solid #c1fff4!important;outline-offset:-2px!important;box-shadow:0 0 0 2px #14252e!important}
.armada-compat button.ac-action:not(:disabled):hover,.armada-compat .ac-nav button:hover{filter:brightness(1.12)}
@keyframes ac-turn{to{transform:rotate(360deg)}}
@media(prefers-reduced-motion:reduce){.armada-compat .ac-loading-dot{animation:none}.armada-compat .ac-disclosure button>.ac-icon:last-child{transition:none}}
`;
