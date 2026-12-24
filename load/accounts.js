// Separate scenario for verification-request queue throughput. Use unique addresses per run.
import http from 'k6/http';
import {check} from 'k6';
export const options={scenarios:{requests:{executor:'shared-iterations',vus:2000,iterations:2000,maxDuration:'5m'}}};
export default function(){
 const base=__ENV.BASE;
 const jar=http.cookieJar();
 http.get(base+'/signup');
 const csrf=jar.cookiesForURL(base).csrftoken?.[0];
 const r=http.post(base+'/signup',{email:'load'+__VU+'-'+__ENV.RUN+'@example.com',password:__ENV.LOAD_PASSWORD},{headers:{'X-CSRFToken':csrf,'Referer':base+'/signup'},redirects:0});
 check(r,{'signup accepted':r=>r.status===302});
}
