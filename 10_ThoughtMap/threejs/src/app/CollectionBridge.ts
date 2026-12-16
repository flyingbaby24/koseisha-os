import type { SearchScreen } from "./SearchScreen";
import type { SelectedDocumentView } from "./DocumentSelectionResolver";

const collection = "https://thoughtmap.jinn-project.com";
const research = "https://koseisha-os.onrender.com";
type Entry = [string,string,string,string]; // approved id, title, medium, article key
const normalize = (s: string) => s.normalize("NFC").trim();

export function candidates(rows: Entry[], item: SelectedDocumentView | null) {
  if (!item) return {exact:false, works:[]};
  const key = item.url?.match(/^https:\/\/note\.com\/flying_baby\/n\/(n[a-f0-9]+)\/?(?:[?#].*)?$/)?.[1];
  if (item.source === "user_note" && key) {
    const hits = rows.filter(row => row[3] === key);
    if (hits.length) return {exact:true,works:hits};
  }
  return {exact:false,works:rows.filter(row=>normalize(row[1])===normalize(item.title))};
}

// No query, search result, map node, account data or private ID leaves this origin.
export function connectCollection(screen: SearchScreen) {
  const features = screen.state.getState().features;
  if (location.origin !== research || features.deployment_mode !== "public-demo" || features.library_enabled) return;
  const embedded = window.parent !== window;
  const strip = document.createElement("nav");
  strip.className = "tm-collection";
  strip.setAttribute("aria-label","ThoughtMap");
  const host = document.getElementById("app")!;
  const setVisible = (show: boolean) => {
    strip.hidden = !show;
    host.classList.toggle("tm-with-collection",show);
  };
  host.before(strip);
  if (!embedded) {
    const link = document.createElement("a");
    link.href = collection + "/";
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = "作品探索 / Collection ↗";
    const title = document.createElement("strong");
    title.textContent = "文章・思想 / Research";
    strip.append(link,title);
    setVisible(true);
    return;
  }
  setVisible(false);
  let rows: Entry[] = [];
  let en = false;
  let last: SelectedDocumentView | null = null;
  function render() {
    const item = screen.resolver.resolve(screen.state.getState());
    if (last?.doc_id === item?.doc_id && last?.url === item?.url && last?.title === item?.title) return;
    last = item;
    const {exact,works} = candidates(rows,item);
    strip.replaceChildren();
    setVisible(works.length > 0);
    if (!works.length) return;
    const tag = document.createElement("strong");
    tag.textContent = exact ? (en?"Article ID match":"記事ID一致") : (en?"Same title only":"同名候補");
    strip.append(tag);
    works.forEach(([id,title,medium],index)=>{
      const visit = document.createElement("button");
      const kind = en ? ({"文章":"Text","音楽":"Music","MV":"MV"}[medium] || medium) : medium;
      visit.textContent = (en?"Open in Archive":"展示室で開く")+" · "+kind+(works.length>1?" "+(index+1):"")+" ↗";
      visit.title = title;
      visit.onclick=()=>window.parent.postMessage({type:"tm:exhibit",id},collection);
      strip.append(visit);
    });
  }
  let previous=screen.state.getState();
  screen.state.subscribe(s=>{
    const changed=s.selectedDocId!==previous.selectedDocId || s.mapNodes!==previous.mapNodes || s.results!==previous.results;
    previous=s;
    if(changed) render();
  });
  window.addEventListener("message", event=>{
    if (event.source !== window.parent || event.origin !== collection) return;
    const data = event.data;
    if (data?.type==="tm:catalogue" && !rows.length && Array.isArray(data.rows) && data.rows.length<=5000) {
      if (!data.rows.every((r:unknown)=>Array.isArray(r) && r.length===4 && r.every(t=>typeof t==="string") && /^[0-9a-f]{24}$/.test(r[0] ?? ""))) return;
      rows=data.rows;
      en=data.en===true;
      screen.setGuideLanguage(!en);
      last=null;
      render();
      window.parent.postMessage({type:"tm:linked"},collection);
    }
    if (data?.type==="tm:find") {
      const work=rows.find(row=>row[0]===data.id);
      if (!work) return;
      screen.state.setSource("");
      screen.state.setFilter("");
      screen.state.setMode("keyword");
      screen.state.setQuery(work[1]);
      void screen.search.search();
    }
  });
  window.parent.postMessage({type:"tm:research"},collection);
}
