# 매크로와 반복문으로 그룹별 분석하기

내장 예제 auto.dta를 사용합니다. 첫 블록은 메모리 데이터를 교체하므로 필요한 자료를 먼저 저장하세요.

```stata
sysuse auto, clear
```

## 변수별 요약과 그룹별 회귀분석

아래 블록의 **AI 수정**을 선택하고 “local measures에 length를 추가하고 global sp_controls에 mpg를 넣어줘. 두 반복문은 유지해줘.”라고 요청해 보세요.

```stata
local measures "price mpg"
global sp_controls "weight"
foreach v of local measures {
    summarize `v'
    scatter `v' weight
}
forvalues g = 0/1 {
    regress price $sp_controls if foreign == `g', vce(robust)
}
```
