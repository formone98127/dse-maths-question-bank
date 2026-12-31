# 2014 經濟 P1 ENG — 含圖題頁碼定位表（初稿）

來源 PDF：`dsepaper_hk\經濟\2014\…Past Paper Paper 1.pdf`（**英文卷**；唔用 `卷一.pdf`）  
300dpi 頁影像：`_work_econ_ocr\2014_P1_ENG_pages_300\p01.png` … `p16.png`（共 16 頁）  
定位方法：英文 PDF 頁序＋300dpi 頁影像＋PaddleOCR boxes 自動對齊；**含圖題位置暫標 TBD，待人手對頁覆核**。

## 含圖題候選定位表（TBD — 待人手覆核）

| 題號 | PDF 頁（1-based） | 頁影像 | 同頁其他題 | 備註 |
|---|---:|---|---|---|
| Q10 | 4 | `p04.png` | Q8–11 | TBD（待人手覆核圖位；自動偵測：keyword:following graph） |
| Q14 | 5 | `p05.png` | Q12–14 | TBD（待人手覆核圖位；自動偵測：axis_label:Price ($),→ Quantity） |
| Q15 | 6 | `p06.png` | Q15–16 | TBD（待人手覆核圖位；自動偵測：keyword:following supply-demand, axis_label:→ Number） |
| Q24 | 9 | `p09.png` | Q24–25 | TBD（待人手覆核圖位；自動偵測：keyword:following diagram） |
| Q27 | 10 | `p10.png` | Q26–28 | TBD（待人手覆核圖位；自動偵測：keyword:above diagram, axis_label:Price level,SRAS, vertical_gap:390px） |
| Q29 | 11 | `p11.png` | Q29–32 | TBD（待人手覆核圖位；自動偵測：axis_label:price level） |
| Q39 | 13 | `p13.png` | Q38–40 | TBD（待人手覆核圖位；自動偵測：keyword:diagram, axis_label:% change in real GDP,price level） |
| Q45 | 15 | `p15.png` | Q44–45 | TBD（待人手覆核圖位；自動偵測：keyword:following diagram, axis_label:→ Quantity, vertical_gap:339px） |

## 全卷頁碼對齊表（自動生成）

| PDF 頁（1-based） | 頁影像 | 涵蓋題號 | 疑似含圖題（TBD） |
|---:|---|---|---|
| 1 | `p01.png` | 封面／指示頁（無題目） | — |
| 2 | `p02.png` | Q1–Q4（Q1, Q2, Q3, Q4） | — |
| 3 | `p03.png` | Q5–Q7（Q5, Q6, Q7） | — |
| 4 | `p04.png` | Q8–Q11（Q8, Q9, Q10, Q11） | Q10 (TBD) |
| 5 | `p05.png` | Q12–Q14（Q12, Q13, Q14） | Q14 (TBD) |
| 6 | `p06.png` | Q15–Q16（Q15, Q16） | Q15 (TBD) |
| 7 | `p07.png` | Q17–Q19（Q17, Q18, Q19） | — |
| 8 | `p08.png` | Q20–Q23（Q20, Q21, Q22, Q23） | — |
| 9 | `p09.png` | Q24–Q25（Q24, Q25） | Q24 (TBD) |
| 10 | `p10.png` | Q26–Q28（Q26, Q27, Q28） | Q27 (TBD) |
| 11 | `p11.png` | Q29–Q32（Q29, Q30, Q31, Q32） | Q29 (TBD) |
| 12 | `p12.png` | Q33–Q37（Q33, Q34, Q35, Q36, Q37） | — |
| 13 | `p13.png` | Q38–Q40（Q38, Q39, Q40） | Q39 (TBD) |
| 14 | `p14.png` | Q41–Q43（Q41, Q42, Q43） | — |
| 15 | `p15.png` | Q44–Q45（Q44, Q45） | Q45 (TBD) |
| 16 | `p16.png` | — | — |

**狀態（自動初稿）**：已定位 45/45 題（缺題號：無）；疑似含圖題 8 題均標 TBD，待人手逐頁覆核後更新 `fig_audit.md` 並嵌入向量重繪圖。
