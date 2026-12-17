"""Fandom: безопасное обновление ролей. Запустить из папки Fandom_Final."""
from pathlib import Path
from datetime import datetime
import shutil
import sys

# Точные участки изменяемых файлов (остальной код сохраняется).
DATA = {'schema.sql': [('ALTER TABLE users ADD COLUMN IF NOT EXISTS invited BOOLEAN NOT NULL DEFAULT FALSE;', 'ALTER TABLE users ADD COLUMN IF NOT EXISTS invited BOOLEAN NOT NULL DEFAULT FALSE;\n-- FALSE: обычная автоматическая роль. TRUE: решение администратора имеет приоритет.\nALTER TABLE users ADD COLUMN IF NOT EXISTS role_manually_set BOOLEAN NOT NULL DEFAULT FALSE;')], 'app/account_security.py': [('    return {k: user[k] for k in ("id", "username", "email", "role_id", "is_banned", "email_verified")} | {"role":{"name": user["role_name"]}}', '    return {k: user[k] for k in ("id", "username", "email", "role_id", "is_banned", "email_verified",\n                                 "created_at", "role_manually_set")} | {\n        "role": {"name": user["role_name"]},\n        "creator_available_at": user["created_at"] + timedelta(hours=24),\n    }'), ('def get_user(db, user_id, lock=False):\n    return one(db, USER_SELECT + " WHERE u.id=%s" + (" FOR UPDATE OF u" if lock else ""), (user_id,))', 'def promote_creators(db, user_id=None):\n    """Чистый SQL: выдаём creator через 24 часа, если админ не зафиксировал роль."""\n    query = """UPDATE users SET role_id=(SELECT id FROM roles WHERE name=\'creator\')\n        WHERE role_id=(SELECT id FROM roles WHERE name=\'user\')\n          AND email_verified AND NOT is_banned AND NOT role_manually_set\n          AND created_at <= now() - interval \'24 hours\'"""\n    if user_id is None:\n        db.execute(query)\n    else:\n        db.execute(query + " AND id=%s", (user_id,))\n\n\ndef get_user(db, user_id, lock=False):\n    # При входе, открытии профиля и запросах с токеном проверяем срок.\n    # Версию токена при автоматическом повышении менять не нужно:\n    # актуальная роль всегда считывается из PostgreSQL.\n    promote_creators(db, user_id)\n    return one(db, USER_SELECT + " WHERE u.id=%s" + (" FOR UPDATE OF u" if lock else ""), (user_id,))')], 'app/validation.py': [('role: Literal["user", "creator", "moderator", "admin"]', 'role: Literal["user", "creator", "moderator", "admin", "auto"]')], 'app/auth_api.py': [('public_user, get_user, token_user, new_session, verification_digest)', 'public_user, get_user, token_user, new_session, verification_digest, promote_creators)'), ('def export_users(admin=Depends(require_admin),db=Depends(get_db)):\n    return [public_user(u) for u in many(db, USER_SELECT+" ORDER BY u.id")]', 'def export_users(admin=Depends(require_admin),db=Depends(get_db)):\n    promote_creators(db)\n    return [public_user(u) for u in many(db, USER_SELECT+" ORDER BY u.id")]'), ('    db.execute("""UPDATE users SET role_id=(SELECT id FROM roles WHERE name=%s),token_version=token_version+1\n        WHERE id=%s""",(data.role,user_id))\n    db.commit()\n    return public_user(get_user(db,user_id))', '    # Выбор «Участник» снимает повышенную роль и отключает автоповышение.\n    # Выбор «auto» возвращает обычное правило 24 часов.\n    automatic = data.role == "auto"\n    role = "user" if automatic else data.role\n    db.execute("""UPDATE users SET role_id=(SELECT id FROM roles WHERE name=%s),\n        role_manually_set=%s, token_version=token_version+1 WHERE id=%s""",\n        (role, not automatic, user_id))\n    result = public_user(get_user(db,user_id))\n    db.commit()\n    return result')], 'launch.py': [('INSERT INTO users(username,email,password_hash,role_id,email_verified)\n              VALUES (%s,%s,%s,(SELECT id FROM roles WHERE name=%s),TRUE)', 'INSERT INTO users(username,email,password_hash,role_id,email_verified,role_manually_set)\n              VALUES (%s,%s,%s,(SELECT id FROM roles WHERE name=%s),TRUE,TRUE)'), ('role_id=EXCLUDED.role_id,email_verified=TRUE,is_banned=FALSE,token_version=users.token_version+1', 'role_id=EXCLUDED.role_id,email_verified=TRUE,is_banned=FALSE,role_manually_set=TRUE,token_version=users.token_version+1')], 'app/static/js/site.js': [('function profile(){\n  markNav("");', 'function creatorStatus(account){\n  if(account.role.name!=="user")return "";\n  if(account.role_manually_set)return "Роль установлена администратором. Автоповышение отключено.";\n  return "Роль творца будет доступна: "+dateText(account.creator_available_at)+" (через 24 часа с регистрации).";\n}\nfunction profile(){\n  markNav("");'), ('</strong></div><div class="form-actions"><a href="/" class="button primary">К сообществам →</a>', '</strong></div>\'+(creatorStatus(user)?\'<p class="message">\'+esc(creatorStatus(user))+\'</p>\':"")+\'<div class="form-actions"><a href="/" class="button primary">К сообществам →</a>'), ('  const rows=await request("/reports/");if(version!==screenVersion)return;\n  main.innerHTML=', '  const rows=await request("/reports/");\n  const accounts=user.role.name==="admin"?await request("/auth/users/export"):[];\n  if(version!==screenVersion)return;\n  const userOptions=accounts.filter(a=>num(a.id)!==num(user.id)).map(a=>\'<option value="\'+num(a.id)+\'">\'+esc(a.username)+\' · №\'+num(a.id)+\' · \'+esc(roleNames[a.role.name])+\'</option>\').join("");\n  main.innerHTML='), ('<h3>Назначение роли</h3><form id="role-form" class="form-stack"><label class="field">ID пользователя<input type="number" name="user" min="1" required></label><label class="field">Роль<select name="role">\'+Object.entries(roleNames).map(([k,v])=>\'<option value="\'+k+\'">\'+v+\'</option>\').join("")+\'</select></label>', '<h3>Управление ролями</h3><p>Творец автоматически выдаётся через 24 часа. Выбери «Участник (снять роль)», чтобы отменить автоповышение.</p><form id="role-form" class="form-stack"><label class="field">Пользователь<select name="user" required><option value="">Выбери аккаунт</option>\'+userOptions+\'</select></label><label class="field">Роль<select name="role"><option value="user">Участник (снять роль)</option><option value="creator">Творец</option><option value="moderator">Модератор</option><option value="admin">Администратор</option><option value="auto">Автоматическая роль (24 часа)</option></select></label>'), ('  bindForm("#role-form",async(data,form)=>{await request("/auth/users/"+num(data.get("user"))+"/role",{method:"PUT",body:{role:data.get("role")}});setMessage($(".message",form),"Роль назначена.");});', '  bindForm("#role-form",async(data,form)=>{\n    const account=await request("/auth/users/"+num(data.get("user"))+"/role",{method:"PUT",body:{role:data.get("role")}});\n    const option=Array.from(form.elements.user.options).find(o=>num(o.value)===num(account.id));\n    if(option)option.textContent=account.username+" · №"+account.id+" · "+roleNames[account.role.name];\n    setMessage($(".message",form),"Текущая роль: "+roleNames[account.role.name]+(account.role_manually_set?" (вручную)":" (автоматически)"));\n  });'), ('  try{\n    if(path==="/")await home(version);', '  try{\n    // При переходе на страницу обновляем текущую роль с сервера.\n    if(tokens)await getUser();\n    if(version!==screenVersion)return;\n    if(path==="/")await home(version);')], 'README.md': [('## Роли и проверка', '## Роли и проверка\n- После регистрации и подтверждения почты обычный участник получает роль «Творец» по истечении 24 часов. Срок считается с created_at, а повышение выполняется при следующем входе или обращении с токеном; при просмотре списка администратор также обновляет все доступные роли. Заблокированные и неподтверждённые аккаунты не повышаются.\n- Администратор через «Модерация → Управление ролями» выбирает пользователя и выдаёт или снимает роли. «Участник (снять роль)» отключает автоматическое повышение (role_manually_set=true). «Автоматическая роль (24 часа)» включает его обратно. Роль модератора автоматически не выдаётся. После ручной смены роли пользователю нужно войти заново. Demo-аккаунты сохраняют назначенные учебные роли.\n- При обновлении старой БД обычные подтверждённые аккаунты старше суток получают право на автоповышение. Прошлые ручные снятия без отдельного признака определить невозможно; при необходимости администратор может заново выбрать «Участник (снять роль)».\n')], 'DEFENSE.txt': [('  admin управляет ролями, каталогом и тоже может модерировать/загружать.', '  admin управляет ролями, каталогом и тоже может модерировать/загружать.\n  Через 24 часа после регистрации подтверждённый user автоматически получает creator\n  при следующем запросе к серверу. Ручная смена роли имеет приоритет: поле\n  role_manually_set блокирует автоповышение. Роль moderator назначается вручную.')]}

def main():
    root = Path.cwd()
    if not (root / "app" / "main.py").is_file() or not (root / "schema.sql").is_file():
        print("Открой терминал в папке Fandom_Final (там, где app и START.bat).")
        return 1
    pending = []
    for relative, mappings in DATA.items():
        target = root / relative
        if not target.is_file():
            print("Нет файла:", relative, "— ничего не изменено.")
            return 1
        current = target.read_text(encoding="utf-8-sig")
        updated = current
        for old, new in mappings:
            if new in updated:
                continue
            if updated.count(old) != 1:
                print("Файл отличается от ожидаемой версии:", relative)
                print("Обновление остановлено: ни один файл не перезаписан. Покажи эту строку в чате.")
                return 1
            updated = updated.replace(old, new, 1)
        if updated != current:
            pending.append((relative, target, updated))
    if not pending:
        print("Роли уже обновлены. Запусти START.bat.")
        return 0
    backup = root.parent / ("Fandom_roles_backup_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    for relative, target, _ in pending:
        dest = backup / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, dest)
    try:
        for relative, target, updated in pending:
            target.write_text(updated, encoding="utf-8-sig" if relative=="DEFENSE.txt" else "utf-8")
            print("Обновлён:", relative)
    except Exception:
        for relative, target, _ in pending:
            shutil.copy2(backup / relative, target)
        raise
    print("Готово. Резервная копия:", backup)
    print("Настройки .env, .git, .venv, загрузки и база данных не изменены.")
    print("Теперь запусти START.bat — он добавит новый столбец в существующую БД.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
