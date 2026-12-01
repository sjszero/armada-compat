import { Button, DropdownItem, PanelSection, PanelSectionRow } from '@decky/ui';
import { useRef } from 'react';
import type { ReactNode } from 'react';
import { Icon } from './icons';
import type { IconName } from './icons';
import { rememberPanelFocus, returnToPanel, watchPanelMenu } from './panelReturn';
import { useUiState } from './useUiState';
export { styles } from './theme';

export type Tone = 'normal' | 'warning' | 'success';
export function Action({ children, onClick, disabled = false, focusKey, variant = 'secondary', icon, selected }: {
 children: ReactNode; onClick: (event: MouseEvent) => void; disabled?: boolean; focusKey?: string;
 variant?: 'primary' | 'secondary' | 'ghost' | 'danger'; icon?: IconName; selected?: boolean;
}) {
 return <div className="ac-action-row"><PanelSectionRow><Button className={`ac-action ac-${variant}${selected ? ' ac-selected' : ''}`} disabled={disabled} data-ac-focus={focusKey} aria-pressed={selected} onClick={onClick}>{icon && <Icon name={icon} size={16}/>}<span>{children}</span></Button></PanelSectionRow></div>;
}
export function Badge({ children, tone = 'normal' }: { children: ReactNode; tone?: Tone }) {
 return <span className={`ac-badge ac-badge-${tone}`}>{children}</span>;
}
export function Card({ title, children, tone = 'normal', icon, badge }: { title: string; children: ReactNode; tone?: Tone; icon?: IconName; badge?: ReactNode }) {
 return <div className={`ac-card ac-${tone}`}><div className="ac-card-heading">{(icon || tone !== 'normal') && <Icon name={icon || (tone === 'warning' ? 'warning' : 'check')} size={17}/>}<div className="ac-card-title">{title}</div>{badge}</div>{children}</div>;
}
export function Note({ children }: { children: ReactNode }) { return <div className="ac-note">{children}</div>; }
export function Section({ title, children }: { title: string; children: ReactNode }) {
 return <section className="ac-section" aria-label={title}><div className="ac-section-heading"><h3>{title}</h3></div><PanelSection>{children}</PanelSection></section>;
}
export function PageIntro({ title, description, icon, children }: { title: string; description: string; icon: IconName; children?: ReactNode }) {
 return <header className="ac-page-intro"><div className="ac-page-heading"><Icon name={icon} size={21}/><h2>{title}</h2></div><p>{description}</p>{children && <div className="ac-summary">{children}</div>}</header>;
}
export function EmptyState({ title, children, icon = 'info' }: { title: string; children: ReactNode; icon?: IconName }) {
 return <div className="ac-empty"><Icon name={icon} size={26}/><div className="ac-empty-title">{title}</div><Note>{children}</Note></div>;
}
export function Loading({ title, children }: { title: string; children?: ReactNode }) {
 return <div className="ac-loading" role="status"><span className="ac-loading-dot" aria-hidden="true"/><div><strong>{title}</strong>{children && <Note>{children}</Note>}</div></div>;
}
export function Disclosure({ id, title, children, defaultOpen = false }: { id: string; title: string; children: ReactNode; defaultOpen?: boolean }) {
 const [panels, setPanels] = useUiState('disclosures');
 const open = panels[id] ?? defaultOpen;
 const contentId = `ac-details-${id}`;
 return <div className="ac-disclosure"><div className="ac-action-row"><PanelSectionRow><Button className="ac-action ac-disclosure" data-ac-focus={`details-${id}`} aria-expanded={open} aria-controls={contentId} onClick={() => setPanels(previous => ({ ...previous, [id]: !open }))}><span>{title}</span><Icon name="chevron" size={15}/></Button></PanelSectionRow></div><div id={contentId} className="ac-disclosure-content" hidden={!open}>{open && children}</div></div>;
}
export type SelectOption = { data: string; label: string };
export function SelectField({ name, label, value, options, disabled = false, onChange }: { name: string; label: string; value: string; options: SelectOption[]; disabled?: boolean; onChange: (value: string) => void }) {
 const root = useRef<HTMLDivElement>(null);
 return <div className="ac-field" ref={root} data-ac-select={name} data-ac-focus={`select-${name}`}><DropdownItem layout="below" childrenContainerWidth="max" label={label} disabled={disabled} rgOptions={options} selectedOption={value} onMenuWillOpen={show => { rememberPanelFocus(root.current?.querySelector('[role="combobox"]') || null); watchPanelMenu(); show(); }} onChange={option => { onChange(String(option.data)); returnToPanel(); }}/></div>;
}
export function Size({ bytes }: { bytes: number }) { return <>{bytes >= 1024 ** 2 ? `${(bytes / 1024 ** 2).toFixed(1)} MiB` : `${Math.ceil(bytes / 1024)} KiB`}</>; }
export async function copy(value: string) {
 const system = (window as any).SteamClient?.System;
 if (system?.CopyTextToClipboard) await system.CopyTextToClipboard(value);
 else await navigator.clipboard.writeText(value);
}
export type Act = (work: () => Promise<void>) => Promise<void>;