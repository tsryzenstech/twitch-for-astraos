// Runs in a page of www.twitch.tv after somebody signed in there (app/phone/src/account.lyra): asks the server of that page, as the page
// itself does, and hands over only what is shown. `q` is what was asked. No password and no key leaves the page.
const key = decodeURIComponent((document.cookie.match('(?:^|; )auth-token=([^;]*)') || [])[1] || ''); if (!key) throw 'signed out';
const gql = async (query, variables) => {
  const r = await fetch('https://gql.twitch.tv/gql', { method: 'POST', headers: { 'Client-Id': 'kimne78kx3ncx6brgo4mv6wki5h1ko', Authorization: 'OAuth ' + key, 'Content-Type': 'text/plain;charset=UTF-8' }, body: JSON.stringify({ query, variables: variables || {} }) });
  if (r.status === 401) throw 'signed out'; let j; try { j = await r.json(); } catch { throw 'empty'; } if (!j.data) throw 'empty'; if (!j.data.currentUser) throw 'signed out'; return j.data.currentUser;
};
switch (q.do) {
  case 'me': { const u = await gql('{currentUser{id login displayName profileImageURL(width:150) followers{totalCount}}}'); return { id: u.login, num: u.id, name: u.displayName || u.login, face: u.profileImageURL || '', fans: (u.followers || {}).totalCount || 0 }; }
  case 'follows': { const l = []; let c = null; for (let i = 0; i < 6; i++) { const f = (await gql('query($c:Cursor){currentUser{follows(first:100,order:DESC,after:$c){edges{cursor node{id login displayName profileImageURL(width:70)}} pageInfo{hasNextPage}}}}', { c })).follows || {}; const e = (f.edges || []).filter(x => x && x.node); for (const x of e) l.push({ id: x.node.login, num: x.node.id, who: x.node.displayName || x.node.login, face: x.node.profileImageURL || '' }); if (!e.length || !(f.pageInfo || {}).hasNextPage) break; c = e[e.length - 1].cursor; } return { list: l }; }
  case 'games': { const u = await gql('{currentUser{followedGames(first:50){nodes{name displayName viewersCount boxArtURL(width:285,height:380)}}}}'); return { list: ((u.followedGames || {}).nodes || []).filter(Boolean) }; }
}
throw 'not known: ' + q.do;
