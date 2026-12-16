import {expect, test} from "vitest";
import {candidates} from "../src/app/CollectionBridge";
const doc={doc_id:"test",source:"user_note",title:"Title",author:"A",origin:"search" as const, similarity:null,parameters:null,url:"https://note.com/flying_baby/n/nacbe"};
const list:Parameters<typeof candidates>[0]=[["a","Title","音楽",""],["b","New title","文章","nacbe"],["c","Title","文章","n11"]];
test("scoped public article ID takes precedence over title",()=>{
  expect(candidates(list,doc)).toEqual({exact:true,works:[list[1]]});
});
test("never merge titles or trust another publisher's URL",()=>{
  expect(candidates(list,{...doc,url:doc.url.replace("flying_baby","other")})).toEqual({exact:false,works:[list[0],list[2]]});
  expect(candidates(list,null).works).toHaveLength(0);
});
