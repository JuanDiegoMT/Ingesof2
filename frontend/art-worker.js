const ART_CACHE='agrodecide-art-v1';
self.addEventListener('install',event=>event.waitUntil(self.skipWaiting()));
self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()));
self.addEventListener('fetch',event=>{
  const url=new URL(event.request.url);
  if(event.request.method!=='GET'||url.origin!==self.location.origin||!url.pathname.includes('/assets/environments/'))return;
  event.respondWith(caches.open(ART_CACHE).then(async cache=>{
    const cached=await cache.match(event.request);
    const update=fetch(event.request).then(response=>{if(response.ok)cache.put(event.request,response.clone());return response;});
    if(cached){event.waitUntil(update.catch(()=>{}));return cached;}
    return update;
  }));
});
