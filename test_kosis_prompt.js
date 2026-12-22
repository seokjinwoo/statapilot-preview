const assert=require('node:assert/strict')
const fs=require('node:fs')
const vm=require('node:vm')
const source=fs.readFileSync(__dirname+'/app.js','utf8')
const context={}
vm.runInNewContext(source.slice(source.indexOf('function kosisTopic('),source.indexOf('async function saveKosis(')),context)
const {kosisPrompt,kosisDownload,wantsKosis}=context
for(const prompt of ['시도별 합계출산율 다운해줘','KOSIS 2024년 실업률 다운로드해줘','시군구별 조혼인율 내려받아줘','코시스 합계출산율 다운받아줘']){
 const q=kosisPrompt(prompt)
 assert(wantsKosis(q),prompt)
 assert.equal(kosisDownload(q).only,true)
}
for(const prompt of ['다운해줘','그 자료 다운해줘','CSV로 다운로드해줘']){
 const q=kosisPrompt(prompt,'2024년 시도별 합계출산율 검색해줘')
 assert(q.includes('2024년 시도별 합계출산율'))
 assert(wantsKosis(q))
}
assert.equal(kosisDownload(kosisPrompt('실업률을 엑셀로 다운로드해줘')).format,'xlsx')
assert.equal(kosisDownload(kosisPrompt('합계출산율 다운로드하고 그래프 그려줘')).only,false)
for(const t of ['현재 데이터 다운로드','OECD 실업률 다운로드','다운해줘','합계출산율 다운로드 방법','시도별 합계출산율 다운받지 마','자동차 가격과 연비 그래프 그려줘']){
 assert(!wantsKosis(kosisPrompt(t)),t)
}
