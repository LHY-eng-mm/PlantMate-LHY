import axios from 'axios';
export const api=axios.create({baseURL:'/api/v1'});
api.interceptors.request.use(c=>{const t=localStorage.getItem('admin_token');if(t)c.headers.Authorization=`Bearer ${t}`;return c});
api.interceptors.response.use(r=>r,e=>{if(e.response?.status===401){localStorage.removeItem('admin_token');location.href='/login'}return Promise.reject(e)});
