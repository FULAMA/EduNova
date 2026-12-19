import {useCallback,useEffect,useMemo,useState} from 'react'
import {useCurrentUser} from '../auth/components/useCurrentUser'
import { useSchoolBranding } from '../setup/school-branding'
import {getOnboardingSteps,onboardingStorageKey} from './onboarding'
import './FirstRunTour.css'
export default function FirstRunTour(){
 const user=useCurrentUser()
 const {branding}=useSchoolBranding()
 const steps=useMemo(()=>getOnboardingSteps(user.role,branding.platform_name),[user.role,branding.platform_name]),key=onboardingStorageKey(user.id,user.role)
 const done=()=>{try{return localStorage.getItem(key)==='done'}catch{return false}}
 const [index,setIndex]=useState(0),[open,setOpen]=useState(()=>!done()||new URLSearchParams(window.location.search).get('tour')==='1')
 const step=steps[index]
 useEffect(()=>{if(!open)return;const el=document.querySelector<HTMLElement>(step.target);el?.scrollIntoView?.({block:'nearest'});el?.classList.add('app-tour__target');return()=>el?.classList.remove('app-tour__target')},[step,open])
 const close=useCallback(()=>{try{localStorage.setItem(key,'done')}catch{/* local persistence optional */}setOpen(false);document.querySelector<HTMLElement>('[data-tour-target="help"]')?.focus()},[key])
 useEffect(()=>{function replay(){setIndex(0);setOpen(true)}window.addEventListener('edunova:replay-tour',replay);return()=>window.removeEventListener('edunova:replay-tour',replay)},[])
 useEffect(()=>{if(!open)return;const fn=(e:KeyboardEvent)=>{if(e.key==='Escape')close()};document.addEventListener('keydown',fn);return()=>document.removeEventListener('keydown',fn)},[open,close])
 if(!open)return null
 return <div className="app-tour"><button className="app-tour__backdrop" aria-label="Fermer le parcours" onClick={close}/><section className="app-tour__dialog" role="dialog" aria-modal="true" aria-labelledby="app-tour-title"><div className="app-tour__meta"><span>PRISE EN MAIN</span><span>{index+1}/{steps.length}</span></div><div className="app-tour__progress"><span style={{width:((index+1)/steps.length*100)+'%'}}/></div><p>ÉTAPE {index+1}</p><h2 id="app-tour-title">{step.title}</h2><div className="app-tour__description">{step.description}</div><footer><button className="app-tour__skip" onClick={close}>Passer</button><div>{index>0?<button className="app-tour__skip" onClick={()=>setIndex(index-1)}>Précédent</button>:null}<button className="app-tour__next" onClick={()=>index===steps.length-1?close():setIndex(index+1)}>{index===steps.length-1?'Terminer':'Suivant'}</button></div></footer></section></div>
}
