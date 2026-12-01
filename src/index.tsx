import { definePlugin } from '@decky/api';
import { Content } from './Content';
import { Icon } from './icons';
import { clearPanelReturn } from './panelReturn';
export default definePlugin(()=>({
 name:'Armada Compat',
 content:<Content />,
 icon:<Icon name="shield" size={24}/>,
 onDismount() {clearPanelReturn();},
}));