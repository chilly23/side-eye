import React, {useState} from 'react';
import {createRoot} from 'react-dom/client';
import CrystalizedBall from './CrystalizedBall';
import GlassIcons from './GlassIcons';
import './scene.css';

class GraphicsBoundary extends React.Component {
  state={failed:false};
  static getDerivedStateFromError(){return {failed:true};}
  render(){return this.state.failed?<main><div className="fallback" style={{display:'block'}}>?<small>Graphics taking a nap. Controls still work.</small></div></main>:this.props.children;}
}
function Companion() {
  const [state, setState] = useState({reduced:false, active:false});
  window.setOrbState = next => {window.sideEyeFps=next.compact?15:24;setState(s => ({...s, ...next}));};
  return <main className={state.reduced ? 'still' : ''}>
    <div className="wave"/><div className="wave second"/>
    <div className="dust">{Array.from({length:24},(_,i)=><i key={i} style={{left:`${(i*37)%100}%`,top:`${(i*61)%100}%`,animationDelay:`-${i*.7}s`}}/>)}</div>
    <CrystalizedBall preset="plasma" color="#F25BD0" size={.82} strands={8} crackle={1} flares={1} sparks={1} glow={1.15}
      speed={1.8} dustSpeed={2.4} motion="orbit" sway={.9} depth={.8} twinkle={.65}
      fill={state.active?.72:.65} particleCount={9000} interactive={!state.reduced}
      hoverStrength={.9} paused={state.reduced} intro={!state.reduced}/>
    <div className="fallback">◉<small>Graphics taking a nap. Controls still work.</small></div>
  </main>;
}
const glyphs = ['scan-eye','notebook-pen','sliders-horizontal'].map(name=><img src={name+'.svg'} width="100%" height="100%"/>);
function Navigation(){const [nav,setNav]=useState({reduced:false,selected:0});const reduced=nav.reduced;window.setOrbState=s=>{window.sideEyeReduced=!!s.reduced;setNav(n=>({...n,...s}))};return <nav><GlassIcons items={['Companion','Reports','Connection'].map((label,i)=>({label,className:nav.selected===i?'is-selected':'',icon:glyphs[i],color:'#ffffff',href:`index.html?tab=${i}`}))} size={45} gap={64} columns={3} roundness={1} refraction={.8} bevel={.6} dispersion={0} frost={.2} shine={.85} tint="#dfdfdf" tintOpacity={.12} iconColor="#ffffff" plate="none" spread={0} hover={reduced?"none":"press"} parallax={0} intro={!reduced} labels="always" theme="dark"/></nav>}
createRoot(document.getElementById('root')).render(<GraphicsBoundary>{location.hash==='#nav'?<Navigation/>:<Companion/>}</GraphicsBoundary>);
