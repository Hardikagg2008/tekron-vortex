// k6 run -e BASE=http://localhost:8000 -e EVENT=1 -e USERS_FILE=... load/registration.js
import http from 'k6/http';
import {check} from 'k6';
import {SharedArray} from 'k6/data';
const users=new SharedArray('users',()=>JSON.parse(open(__ENV.USERS_FILE)));
export const options={
  scenarios:{active:{executor:'constant-vus',vus:2000,duration:'2m'}},
  thresholds:{http_req_failed:['rate<0.01'],http_req_duration:['p(95)<1000']}
};
const base=__ENV.BASE;
function post(path,data){
  const csrf=http.cookieJar().cookiesForURL(base).csrftoken?.[0];
  return http.post(base+path,data,{headers:{'X-CSRFToken':csrf||'','Referer':base+path},redirects:0});
}
export default function(){
  const u=users[(__VU-1)%users.length];
  http.get(base+'/login');
  let r=post('/login',{email:u.email,password:u.password});
  check(r,{'login accepted':r=>r.status===302});
  http.get(base+'/register/bgmi/squad');
  r=post('/register/bgmi/squad',{event:__ENV.EVENT,team:'Load '+__VU,...Object.fromEntries([0,1,2,3].flatMap(i=>[['name'+i,'Player '+__VU+'-'+i],['uid'+i,String(10000000+__VU*4+i)]]))});
  check(r,{'registration accepted':r=>r.status===302});
  const p=http.get(base+'/payments').body.match(/\/payment\/([0-9a-f-]+)\/start/);
  if(p){r=post('/payment/'+p[1]+'/start',{});check(r,{'payment initiated':r=>r.status===200});}
}
