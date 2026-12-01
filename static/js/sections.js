async function getState(){
 const response=await fetch('/api/state',{cache:'no-store'});
 if(!response.ok)throw new Error(`State request failed (${response.status})`);
 return response.json();
}
async function trigger(type){
 const zone=document.getElementById('targetZone')?.value||'Z-02';
 const msg=document.getElementById('setupMsg');
 if(msg)msg.textContent='Applying event…';
 try{
  const response=await fetch('/api/event',{
   method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({type,zone_id:zone,severity:'major'})
  });
  const data=await response.json();
  if(msg)msg.textContent=data.message||(data.ok?'Event submitted':'Could not apply event');
  if(!response.ok)throw new Error(data.message||'Event request failed');
  await refreshSections();
 }catch(error){
  if(msg)msg.textContent=error.message||'Could not connect to the mission server.';
  console.error(error);
 }
}
async function refreshSections(){
 const s=await getState();
 const $=id=>document.getElementById(id);
 if($('dashTeams'))$('dashTeams').textContent=String(s.active_teams).padStart(2,'0');
 if($('dashRescued'))$('dashRescued').textContent=`${String(s.rescued).padStart(2,'0')} / ${s.total_survivors}`;
 if($('dashCritical'))$('dashCritical').textContent=String(s.critical_zones).padStart(2,'0');
 if($('dashZones'))$('dashZones').innerHTML=(s.priority_zones||[]).map(z=>`<tr><td>${z.id} · ${z.name}</td><td>${z.survivors-z.rescued}</td><td>${z.priority}</td><td>${z.status}</td></tr>`).join('');
 if($('zonesTable'))$('zonesTable').innerHTML=(s.priority_zones||[]).map(z=>`<tr><td>${z.id}</td><td>${z.building}</td><td>${z.survivors-z.rescued}</td><td>${z.priority}</td><td>${z.priority_score}</td><td>Urgency ${z.priority_components.urgency} · Survivors ${z.priority_components.survivors} · Hazard ${z.priority_components.hazard} · Wait ${z.priority_components.waiting} · Opportunity ${z.priority_components.opportunity}</td><td>${z.status}</td></tr>`).join('');
 if($('squadsTable'))$('squadsTable').innerHTML=s.teams.map(t=>`<tr><td>${t.name}</td><td>${t.status}</td><td>${t.zone||'—'}</td><td>${t.rescued}</td><td><a class="page-link" href="/command-centre">INSPECT IN SCENE ↗</a></td></tr>`).join('');
 if($('ambulanceTable'))$('ambulanceTable').innerHTML=s.ambulances.map(a=>`<tr><td>${a.name}</td><td>${a.status}</td><td>${a.position.join(', ')}</td></tr>`).join('');
 if($('reportClock'))$('reportClock').textContent=s.clock;
 if($('reportRescued'))$('reportRescued').textContent=s.rescued;
 if($('reportEvents'))$('reportEvents').textContent=s.events.length;
 if($('reportEventsTable'))$('reportEventsTable').innerHTML=s.events.map(e=>`<tr><td>${e.time}</td><td>${e.type}</td><td>${e.message}</td></tr>`).join('');
}
(async()=>{
 try{
  await refreshSections();
  // Keep dashboard, zone, resource and report pages in sync with the running mission.
  window.setInterval(()=>refreshSections().catch(error=>console.error(error)),1200);
 }catch(error){console.error('Could not load ResQVision mission state:',error);}
})();
