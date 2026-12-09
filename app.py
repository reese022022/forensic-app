import flet as ft
import sqlite3
from datetime import datetime
from pathlib import Path
import os

# ==================== 数据层 ====================

SCENE_TYPES = [
    ("FALL", "高坠",
     "两点一线：起坠点、落地点、坠落路径。必须测量垂直高度与水平位移；"
     "起坠点蹬踏痕、指印朝向是判断“如何离开起坠点”的关键。"),
    ("HANGING", "缢死",
     "索沟提空与八字不交是鉴别自缢与勒死的核心；绳结必须原位固定，不拆解。"
     "扼死伪装自缢时，索沟下方或颈侧可检见指压痕和新月形划痕。"),
    ("DROWNING", "溺死",
     "口鼻蕈样泡沫、手中异物、鹅皮样改变是生前入水的重要指征；"
     "泡沫会随死后时间消失，必须优先拍摄。入水点勘验不可省略。"),
    ("INJURY", "机械性损伤",
     "脱衣前原位固定，逐一记录损伤的部位、形态、大小、方向、生活反应，"
     "并与衣着破损逐一对位；血迹分布形态是推断致伤方式的重要依据。"),
    ("SUDDEN", "猝死",
     "尸表常缺乏显性损伤，重点是隐蔽部位排查：注射针眼、掐痕、口鼻捂压痕。"
     "结论应写“待毒物检验及案情调查后综合判定”，不轻易下自然死亡结论。"),
]

PHOTO_ITEMS = { ... }  # 与原文件相同，此处省略以节省篇幅，实际代码中保留原内容
QC_RULES = { ... }
BASE_BODY = [ ... ]
EXTRA_BODY = { ... }
BODY_ITEMS = {code: BASE_BODY + EXTRA_BODY[code] for code in EXTRA_BODY}
SCENE_SPECIFIC_TEXT = { ... }

# ==================== 存储与权限 ====================

FORENSIC_ROOT = Path("/storage/emulated/0/Forensic")

DEFAULT_NOTE_OPTIONS = ["未见异常", "已检见", "无法判断"]


def resolve_code(value):
    if value is None:
        return SCENE_TYPES[0][0]
    v = str(value)
    for c, n, _ in SCENE_TYPES:
        if c == v:
            return c
    for c, n, _ in SCENE_TYPES:
        if n == v:
            return c
    return SCENE_TYPES[0][0]


async def request_storage_permissions(page: ft.Page) -> bool:
    """Android 运行时请求存储权限；非 Android 环境直接放行。"""
    try:
        plat = str(getattr(page, "platform", "")).lower()
        if "android" not in plat and "ios" not in plat:
            return True
        from flet_permission_handler import PermissionHandler, Permission
        ph = PermissionHandler()
        page.overlay.append(ph)
        page.update()
        try:
            await ph.request(Permission.STORAGE)
        except Exception:
            pass
        try:
            await ph.request(Permission.MANAGE_EXTERNAL_STORAGE)
        except Exception:
            pass
        return True
    except Exception as ex:
        print(f"[权限请求异常] {ex}")
        return False


def main(page: ft.Page):
    page.title = "非正常死亡现勘辅助"
    page.padding = 16

    # ---------- 会话（现场）标识 ----------
    # 格式：时间 + 地点 + 类型，用户可编辑
    default_session = f"{datetime.now().strftime('%Y%m%d_%H%M')}_未命名地点"
    session_name = ft.TextField(
        label="现场标识（时间+地点+类型）",
        value=default_session,
        hint_text="例如：20251209_1430_XX小区_高坠",
        dense=True,
    )

    # ---------- 存储初始化（延迟到权限授予后） ----------
    data_dir_holder = {"path": None}

    def ensure_forensic_dir() -> Path | None:
        if data_dir_holder["path"] is not None:
            return data_dir_holder["path"]
        try:
            FORENSIC_ROOT.mkdir(parents=True, exist_ok=True)
            safe = "".join(
                c for c in (session_name.value or default_session)
                if c not in r'\/:*?"<>|'
            ).strip() or default_session
            session_dir = FORENSIC_ROOT / safe
            (session_dir / "photos").mkdir(parents=True, exist_ok=True)
            data_dir_holder["path"] = session_dir
            return session_dir
        except Exception as ex:
            notify(f"无法创建存储目录：{ex}", error=True)
            return None

    # ---------- 数据库 ----------
    conn = None
    db_path = None

    def init_db():
        nonlocal conn, db_path
        d = ensure_forensic_dir()
        if d is None:
            return
        db_path = d / "forensic.db"
        conn = sqlite3.connect(str(db_path), check_same_thread=False)
        conn.execute("CREATE TABLE IF NOT EXISTS photos (item TEXT, path TEXT, ts TEXT)")
        conn.commit()

    state = {
        "scene_code": SCENE_TYPES[0][0],
        "photo_checks": {},
        "photo_files": {},
        "qc_checks": {},
        "body_checks": {},
        "body_notes": {},
    }

    camera_available = False
    camera = None
    try:
        plat = str(getattr(page, "platform", "")).lower()
        if "android" in plat or "ios" in plat:
            from flet_camera import Camera
            camera = Camera(expand=True)
            camera_available = True
    except Exception:
        camera_available = False

    file_picker = ft.FilePicker()
    for attr in ("services", "overlay"):
        try:
            getattr(page, attr).append(file_picker)
            break
        except Exception:
            continue

    def notify(msg: str, error: bool = False):
        sb = ft.SnackBar(ft.Text(msg),
                         bgcolor=(ft.Colors.RED_400 if error else None))
        try:
            page.show_dialog(sb)
        except Exception:
            try:
                page.snack_bar = sb
                sb.open = True
                page.update()
            except Exception:
                print(f"[通知] {msg}")

    def save_photo_bytes(content: bytes, label: str) -> str | None:
        d = ensure_forensic_dir()
        if d is None or conn is None:
            return None
        fn = f"{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.jpg"
        p = d / "photos" / fn
        p.write_bytes(content)
        conn.execute("INSERT INTO photos VALUES (?,?,?)",
                     (label, str(p), datetime.now().isoformat()))
        conn.commit()
        return str(p)

    def scene_name_of(code: str) -> str:
        for c, n, _ in SCENE_TYPES:
            if c == code:
                return n
        return code

    # ---------- UI 组件 ----------
    scene_dropdown = ft.Dropdown(
        label="现场类型",
        options=[ft.DropdownOption(key=code, text=name) for code, name, _ in SCENE_TYPES],
        value=SCENE_TYPES[0][0],
    )
    guidance = ft.Text(SCENE_TYPES[0][2], size=12)

    photo_col = ft.Column(spacing=6)
    qc_col = ft.Column(spacing=6)
    body_col = ft.Column(spacing=6)

    cause_input = ft.TextField(label="死因初判", multiline=True, min_lines=3)
    manner_dd = ft.Dropdown(
        label="死亡方式初步意见",
        options=[ft.DropdownOption(key=t, text=t) for t in
                 ["待查（依据现有信息不能确定）", "自杀", "他杀", "意外", "自然死亡"]],
        value="待查（依据现有信息不能确定）",
    )

    # ---------- 拍照指导（保持原有逻辑） ----------
    def rebuild_photo():
        photo_col.controls.clear()
        code = state["scene_code"]
        for level, item, req in PHOTO_ITEMS.get(code, []):
            key = (code, level, item)
            count = len(state["photo_files"].get(key, []))

            def on_check(e, k=key):
                state["photo_checks"][k] = e.control.value

            def make_take(k=key, it=item):
                return lambda e: page.run_task(take_photo, k, it)

            row = ft.Row([
                ft.Checkbox(
                    label=f"【{level}】{item}",
                    value=state["photo_checks"].get(key, False),
                    on_change=on_check,
                    expand=True,
                ),
                ft.IconButton(
                    icon=ft.Icons.CAMERA_ALT,
                    tooltip="拍照/选择照片（可多张）",
                    on_click=make_take(),
                ),
                ft.Text(f"已拍 {count} 张",
                        size=10,
                        color=(ft.Colors.GREEN_700 if count > 0 else ft.Colors.GREY_600)),
            ])
            photo_col.controls.append(row)
            photo_col.controls.append(
                ft.Text(f"    {req}", size=10, color=ft.Colors.GREY_600)
            )

    # ---------- 质量把关（不变） ----------
    def rebuild_qc():
        qc_col.controls.clear()
        state["qc_checks"].clear()
        rules = QC_RULES.get(state["scene_code"], []) + QC_RULES["GENERAL"]
        for cat, cond, prompt, sev in rules:
            icon = {"阻断": "🚫", "警告": "⚠️", "提示": "ℹ️"}.get(sev, "•")
            cb = ft.Checkbox(label=f"{icon} [{cat}] {cond}", value=False)
            state["qc_checks"][(cat, cond)] = (sev, cb)
            qc_col.controls.append(cb)
            qc_col.controls.append(ft.Text(prompt, size=10, color=ft.Colors.GREY_700))

    # ---------- 尸表检查（核心改造：下拉/手输 + 自动勾选） ----------
    def rebuild_body():
        body_col.controls.clear()
        code = state["scene_code"]
        for region, item, std in BODY_ITEMS.get(code, BASE_BODY):
            key = (code, item)

            cb = ft.Checkbox(
                label=f"{region}—{item}",
                value=state["body_checks"].get(key, False),
                on_change=lambda e, k=key: state["body_checks"].__setitem__(k, e.control.value),
            )

            note_dd = ft.Dropdown(
                editable=True,
                enable_filter=True,
                enable_search=True,
                hint_text="选择或直接输入所见",
                options=[ft.DropdownOption(key=o, text=o) for o in DEFAULT_NOTE_OPTIONS],
                value=state["body_notes"].get(key, ""),
                dense=True,
                expand=True,
            )

            def make_note_handler(cb_ref, k=key):
                def handler(e):
                    val = e.control.value or ""
                    state["body_notes"][k] = val
                    if val.strip() and not cb_ref.value:
                        cb_ref.value = True
                        page.update()
                return handler

            note_dd.on_change = make_note_handler(cb)

            body_col.controls.append(
                ft.Row([cb], alignment=ft.MainAxisAlignment.START)
            )
            body_col.controls.append(note_dd)
            body_col.controls.append(
                ft.Text(f"    依据 {std}", size=10, color=ft.Colors.GREY_600)
            )

    def refresh_all():
        rebuild_photo()
        rebuild_qc()
        rebuild_body()
        page.update()

    def on_scene_select(e):
        try:
            raw = None
            if e is not None and getattr(e, "control", None) is not None:
                raw = e.control.value
            if raw is None:
                raw = scene_dropdown.value
            new_code = resolve_code(raw)
            state["scene_code"] = new_code
            guidance.value = next((g for c, n, g in SCENE_TYPES if c == new_code),
                                  SCENE_TYPES[0][2])
            refresh_all()
        except Exception as ex:
            import traceback
            traceback.print_exc()

    scene_dropdown.on_select = on_scene_select

    async def take_photo(key, label):
        # 保持原有拍照/文件选择逻辑，但保存路径走 save_photo_bytes / ensure_forensic_dir
        content = None
        if camera_available and camera is not None:
            try:
                photo = await camera.take_photo()
                if photo:
                    content = photo if isinstance(photo, (bytes, bytearray)) else bytes(photo)
            except Exception as ex:
                print(f"相机失败，回退文件选择：{ex}")
        if content is None:
            try:
                files = await file_picker.pick_files(allow_multiple=True)
                if files:
                    added = 0
                    for f in files:
                        try:
                            b = Path(f.path).read_bytes()
                            p = save_photo_bytes(b, label)
                            if p:
                                state["photo_files"].setdefault(key, []).append(p)
                                added += 1
                        except Exception as fe:
                            print(f"保存单张失败：{fe}")
                    if added > 0:
                        notify(f"已添加 {added} 张：{label}")
                        refresh_all()
                    return
            except Exception as ex:
                notify(f"保存失败：{ex}", error=True)
            return
        p = save_photo_bytes(content, label)
        if p:
            state["photo_files"].setdefault(key, []).append(p)
            notify(f"已添加 1 张：{label}")
            refresh_all()

    def body_text() -> str:
        code = state["scene_code"]
        lines = []
        for region, item, std in BODY_ITEMS.get(code, BASE_BODY):
            if state["body_checks"].get((code, item)):
                note = state["body_notes"].get((code, item), "").strip() or "未见异常"
                lines.append(f"{region}—{item}：{note}（依据 {std}）")
        return "\n".join(lines) if lines else "（未勾选尸表检查项）"

    def blocking_unacked():
        return [sev for sev, cb in state["qc_checks"].values()
                if sev == "阻断" and not cb.value]

    def photo_summary() -> str:
        code = state["scene_code"]
        lines = []
        for level, item, _ in PHOTO_ITEMS.get(code, []):
            key = (code, level, item)
            n = len(state["photo_files"].get(key, []))
            if n > 0:
                lines.append(f"【{level}】{item}：{n} 张")
        return "\n".join(lines) if lines else "（未拍摄照片）"

    def gen_scene(e):
        if blocking_unacked():
            notify("存在未确认的阻断级规则，无法生成文书。", error=True)
            return
        d = ensure_forensic_dir()
        if d is None:
            return
        code = state["scene_code"]
        specific = SCENE_SPECIFIC_TEXT.get(code, {})
        out = d / f"{scene_name_of(code)}_现场勘验笔录.txt"
        content = (
            f"现场勘验笔录\n"
            f"时间：{datetime.now()}\n"
            f"现场标识：{session_name.value}\n"
            f"现场类型：{scene_name_of(code)}\n\n"
            f"{specific.get('scene_record_extra', '')}\n\n"
            f"三、拍照情况\n{photo_summary()}\n\n"
            f"四、尸表检验情况\n{body_text()}\n"
        )
        out.write_text(content, encoding="utf-8")
        notify(f"已生成：{out}")

    def gen_body(e):
        if blocking_unacked():
            notify("存在未确认的阻断级规则，无法生成文书。", error=True)
            return
        d = ensure_forensic_dir()
        if d is None:
            return
        code = state["scene_code"]
        specific = SCENE_SPECIFIC_TEXT.get(code, {})
        m = manner_dd.value or ""
        if m.startswith("待查"):
            manner_text = (
                "根据现有尸表检查信息，死亡方式尚不能确定。"
                "建议结合尸体解剖、毒物检验、监控视频及案情调查进一步综合判断。"
            )
        else:
            manner_text = (
                f"初步倾向于{m}。该意见基于现有信息，"
                "最终结论应以全面尸体检验和综合调查为准。"
            )
        out = d / f"{scene_name_of(code)}_尸表情况说明.txt"
        content = (
            f"尸表情况说明\n"
            f"时间：{datetime.now()}\n"
            f"现场标识：{session_name.value}\n"
            f"案件类型：{scene_name_of(code)}\n\n"
            f"一、尸表检查所见\n{body_text()}\n\n"
            f"二、场景专项记录\n{specific.get('body_statement_extra', '')}\n\n"
            f"三、拍照情况\n{photo_summary()}\n\n"
            f"四、死因分析\n{cause_input.value or '（待分析）'}\n\n"
            f"五、死亡方式判断\n{manner_text}\n"
        )
        out.write_text(content, encoding="utf-8")
        notify(f"已生成：{out}")

    # ---------- 启动时：先请求权限，再初始化 ----------
    async def bootstrap():
        ok = await request_storage_permissions(page)
        if ok:
            init_db()
            # 路径初始化完成后刷新 UI（拍照计数依赖 data_dir）
            refresh_all()
        else:
            notify("存储权限未授予，拍照和文书功能可能无法保存。", error=True)
            refresh_all()

    tabs = ft.Tabs(
        selected_index=0,
        length=3,
        expand=True,
        content=ft.Column(
            expand=True,
            controls=[
                ft.TabBar(tabs=[
                    ft.Tab(label="拍照指导"),
                    ft.Tab(label="质量把关"),
                    ft.Tab(label="尸表与文书"),
                ]),
                ft.TabBarView(
                    expand=True,
                    controls=[
                        ft.Column([photo_col], scroll=ft.ScrollMode.AUTO),
                        ft.Column([qc_col], scroll=ft.ScrollMode.AUTO),
                        ft.Column([
                            session_name,
                            ft.Divider(),
                            body_col,
                            ft.Divider(),
                            cause_input,
                            manner_dd,
                            ft.Row([
                                ft.Button(content="生成现场勘验笔录", on_click=gen_scene),
                                ft.Button(content="生成尸表情况说明", on_click=gen_body),
                            ]),
                        ], scroll=ft.ScrollMode.AUTO),
                    ],
                ),
            ],
        ),
    )

    page.add(scene_dropdown, guidance, ft.Divider(), tabs)
    page.run_task(bootstrap)


if __name__ == "__main__":
    ft.run(main)
