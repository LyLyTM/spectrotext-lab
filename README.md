# spectrotext-lab

Lab exact (Fraction, thư viện chuẩn thuần) về cơ chế **giọng nói thành văn
bản thuần**: một câu nói là dãy phone, mỗi phone mang duration (ms), pitch
(Hz), loudness (dB) và hình dạng phổ (formant F1/F2, Hz); "SpectroText"
là bản văn bản của các số đó sau lượng tử hoá lên lưới, sửa giọng là sửa
dòng văn bản, decoder đồ chơi nội suy đường pitch và khôi phục phone từ
số đo. Mọi census liệt kê exact, không lấy mẫu.

> **English summary.** Exact-arithmetic toy inspired only by the abstract
> of arXiv:2612.39974 (SpeechReader). Rendering speech as quantised
> plain text costs ~193 chars per second of speech in this toy. Phone
> identity is carried almost entirely by the formants: recovery from
> measurements alone scores 37/40 with formants only, 34/40 with all
> fields (prosody noise hurts), 27/40 with prosody only. A coarser grid
> can *help* recovery (36/40 at 2x coarser vs 35/40 unquantised) --
> quantisation as denoising. The compositional-edit trap: replacing
> only the phone symbol recovers the target phone 0/34 times because
> the stale formants still describe the old phone; symbol+formants
> recovers 31/34. Repeated pitch edits requantised each round drift up
> to 15 Hz from quantising once (7/8 lines differ after 20 rounds of
> x21/20), while additive loudness edits on an integer grid never
> drift, and on-grid pitch round-trips x6/5 then x5/6 are exact for
> all 45 census values. A syntax validator catches only 36/160
> single-field corruptions -- in-range wrong numbers pass by design.
> Standard library only.

## Nguồn cảm hứng và giới hạn

Chỉ đọc abstract của arXiv:2612.39974, "SpeechReader: Text LLMs
Understand, Edit, and Generate Speech without Ever Hearing It" (Yi-Jen
Shih, Haohe Liu, Puyuan Peng, David Harwath, Abdelrahman Mohamed; nộp
23/12/2026): speech LLM thường phải thích nghi text LLM với biểu diễn
giọng nói, tốn dữ liệu cặp và compute, lại làm suy giảm năng lực text;
SpeechReader mã hoá phổ thành SpectroText — dãy phone kèm duration,
pitch, loudness, hình dạng phổ theo đơn vị vật lý — decoder huấn luyện
bằng tái cấu trúc tổng hợp lại giọng từ bất kỳ SpectroText nào, text LLM
đóng băng đọc/sửa/sinh giọng qua cú pháp + few-shot/skill; đạt tới 83,7%
MMAU test-mini speech, hơn speech LLM đóng/mở tốt nhất 6,9/10,4 điểm
trên sửa hợp thành SpeechEditBench, skill học được giảm WER clone giọng
28,6% xuống 5,4% trên Seed-TTS-eval.

Lab này **không** tái lập encoder/decoder/LLM/benchmark/số đo gốc. Nó tự
hình thức hoá phần kiểm chứng được bằng số học exact: sai số lượng tử
hoá từng trường, khôi phục phone từ số đo (ablation trường, độ thô
lưới, jitter, thang pitch người nói), đại số sửa (giao hoán, drift sửa
lặp, round-trip, bẫy sửa symbol-only), tính cục bộ của decoder, chi phí
ký tự và census bộ kiểm cú pháp.

## Phát hiện chính (benchmark 12 bảng, ~0,4 giây; 21 test)

1. **Chi phí văn bản**: câu 8 phone / 0,91 giây = 176 ký tự, ~193
   ký tự/giây giọng (~1547 bit/giây ở 8 bit/ký tự) — rẻ hơn codec thần
   kinh nhiều bậc nhưng đắt hơn text thường, và lưới mịn hơn gần như
   không tốn thêm ký tự cho tới khi số thập phân xuất hiện.
2. **Sai số lượng tử hoá**: pitch lưới 5 Hz mean|err| 1100/881 ≈ 1,25 Hz,
   worst ~52 cents ở 80 Hz nhưng chỉ ~14 cents ở 300 Hz — lưới Hz đều
   phạt giọng trầm; lưới 1/10/20 Hz worst 11/100/199 cents. Formant
   lưới 50 Hz: 2801 giá trị F1 sụp còn 15 ảnh, va chạm tối đa 200.
3. **Danh tính phone nằm ở formant**: khôi phục từ số đo (8 phone × 5
   jitter) formants-only 37/40, bỏ pitch hoặc bỏ duration 38/40, **mọi
   trường 34/40** — prosody nhiễu kéo nearest-centroid lệch; prosody
   only 27/40, duration only 11/40. Nhầm lẫn còn lại tập trung a↔o.
4. **Lượng tử hoá là khử nhiễu**: không lượng tử hoá 35/40, lưới mặc
   định 34/40, thô gấp đôi 36/40, thô gấp bốn 33/40 — có điểm ngọt ở
   giữa. Formant grid 200→10 Hz chỉ cải thiện 35→37/40 rồi bão hoà.
5. **Jitter phá prosody trước**: jitter ±5–10% khôi phục 24/24 cả hai
   cách; ±20% all-fields sụp 18/24 trong khi formants giữ 21/24.
6. **Thang pitch người nói**: nhân pitch ×3/2 khôi phục raw còn 7/8,
   ×2 còn 6/8 (m→u, o→a); chuẩn hoá pitch theo trung bình câu khôi
   phục đúng 6/6 ở mọi thang 1/2..5/2 — số đo vật lý tuyệt đối cần
   chuẩn hoá tương đối mới bền theo người nói.
7. **Bẫy sửa hợp thành**: thay phone chỉ đổi symbol khôi phục đúng
   phone đích **0/34** (formant cũ vẫn mô tả phone cũ); đổi cả formant
   31/34. LLM sửa SpectroText phải sửa mọi trường phụ thuộc, không chỉ
   nhãn.
8. **Drift sửa lặp**: pitch ×21/20 lặp 20 vòng lượng tử hoá lại mỗi
   vòng lệch tối đa 15 Hz so với lượng tử hoá một lần, 7/8 dòng khác;
   ×6/5 năm vòng lệch 5/8 dòng. Ngược lại loudness cộng trên lưới
   nguyên không bao giờ drift, và round-trip pitch trên lưới ×6/5 rồi
   ×5/6 exact 45/45 — drift là chuyện của sửa nhân + lượng tử hoá lặp,
   không phải mọi sửa.
9. **Đại số sửa**: sửa pitch và duration giao hoán exact; sửa duration
   ×3/2 tổng 910→1380 ms so với đích exact 1365 (lỗi +15 ms do làm
   tròn từng dòng cùng hướng); phone vô thanh pitch 0 không bị sửa
   pitch chạm vào.
10. **Cục bộ decoder**: sửa pitch 1 phone đổi 7/32 mẫu đường pitch nội
    suy; sửa mọi phone đổi 32/32 — sửa dòng văn bản cục bộ cho thay đổi
    âm học cục bộ, trừ khi có chuẩn hoá toàn cục.
11. **Bộ kiểm cú pháp yếu theo thiết kế**: census 160 hỏng một trường
    chỉ bắt 36 (sai khoảng/cú pháp); số sai nhưng trong khoảng — kể cả
    pitch thập phân ngoài lưới 120.5 — qua hết. Cú pháp đúng không bảo
    chứng nội dung đúng.

## Chạy

```bash
python3 -m unittest discover -s tests
python3 benchmarks/bench.py
```

## Việc tiếp (v0.2)

Đọc toàn văn cú pháp SpectroText gốc đối chiếu (trường phổ thật, độ
phân giải in số), decoder có làm trơn formant + loudness, sửa chèn/xoá
phone và census drift của chuỗi sửa hỗn hợp, khôi phục phone có ngữ
cảnh dãy (Viterbi exact), chi phí token theo bộ mã hoá BPE đồ chơi,
chuẩn hoá pitch theo trung vị thay trung bình.
