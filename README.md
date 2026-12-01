# emptycmdc

Repo trống có sẵn bộ skill [Superpowers](https://github.com/obra/superpowers) của Jesse Vincent, cài theo chuẩn [Agent Skills](https://agentskills.io) để dùng với Command Code.

## Fork

Repo này **public** và cho phép fork. Fork bằng nút **Fork** trên GitHub, hoặc:

```bash
git clone https://github.com/johnlucky102/emptycmdc.git
```

Fork trên GitHub sẽ mang theo toàn bộ skill trong `.commandcode/skills/`.

## Cấu trúc

```text
.commandcode/
└── skills/            # 15 skill Superpowers, mỗi skill một thư mục có SKILL.md
AGENTS.md              # bootstrap: nạp skill using-superpowers đầu mỗi phiên
README.md
```

`cmd skills list` (hoặc `/skills` trong phiên) sẽ liệt kê các skill ở mục **Project**.

## Bộ skill Superpowers

| Skill | Dùng khi |
| --- | --- |
| `using-superpowers` | Mở đầu phiên, điểm vào của toàn bộ hệ thống |
| `brainstorming` | Trước khi xây bất cứ thứ gì — làm rõ yêu cầu |
| `writing-plans` | Biến thiết kế đã duyệt thành kế hoạch từng bước |
| `executing-plans` | Thực thi kế hoạch ngay trong phiên hiện tại |
| `subagent-driven-development` | Giao từng task cho subagent, review sau mỗi task |
| `dispatching-parallel-agents` | Chạy nhiều agent song song |
| `test-driven-development` | RED-GREEN-REFACTOR bắt buộc |
| `systematic-debugging` | Debug theo 4 pha tìm root cause |
| `verification-before-completion` | Kiểm chứng trước khi báo "xong" |
| `requesting-code-review` / `receiving-code-review` | Xin và phản hồi review |
| `using-git-worktrees` | Làm việc trên worktree cách ly |
| `finishing-a-development-branch` | Chốt nhánh: merge / PR / bỏ |
| `writing-skills` | Viết skill mới đúng chuẩn |
| `diagnosing-superpowers` | Soi lại một phiên xem skill chạy sai ở đâu |

### Cách gọi

Superpowers viết tài liệu theo cú pháp Claude plugin (`superpowers:brainstorming`). Trong Command Code, dùng:

```text
/skill:brainstorming xây tính năng đăng nhập
/skill:writing-plans
```

hoặc gõ `/skill:` để mở danh sách toàn bộ skill.

## Cập nhật skill từ upstream

Skills được copy nguyên văn từ `obra/superpowers`, không sửa nội dung để dễ merge:

```bash
git clone --depth 1 https://github.com/obra/superpowers.git /tmp/superpowers
cp -r /tmp/superpowers/skills/* .commandcode/skills/
git add .commandcode/skills
git commit -m "chore: update superpowers skills"
```

## Ghi chú

- `.commandcode/settings.json`, `settings.local.json` và `taste/` là trạng thái riêng của máy, không commit.
- Superpowers gốc còn có plugin hook, marketplace và script cài cho từng harness; repo này chỉ đóng gói phần skill (chuẩn Agent Skills) — đủ để Command Code nạp và tự kích hoạt.
- Giấy phép skill: MIT, theo repo `obra/superpowers`.
