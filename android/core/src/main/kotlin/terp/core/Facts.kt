package terp.core

/** What a page says about itself. */
internal object Facts {
    internal fun cannotUndo(line: String) = gone.any { it !in lasting && it in line }
    internal fun lasts(line: String) = lasting.any { it in line }
    private val lasting = listOf("permanently", "forever", "endgültig", "permanentemente", "definitivamente", "définitivement", "definitief", "trwale", "kalıcı olarak", "навсегда", "назавжди",
        "영구", "نهائيا", "हमेशा के लिए", "secara permanen", "vĩnh viễn").map(Gate::plain).toSet()
    private val gone = listOf("cannot be undone", "can't be undone", "can’t be undone", "can not be undone", "permanently", "forever", "irreversible", "cannot be recovered", "can't be recovered", "can’t be recovered",
        "endgültig", "unwiderruflich", "nicht rückgängig", "no se puede deshacer", "permanentemente", "definitivamente", "définitivement", "irréversible", "não pode ser desfeita", "não é possível desfazer",
        "non può essere annullata", "irreversibile", "niet ongedaan", "definitief", "nie można cofnąć", "trwale", "kan inte ångras", "kan ikke fortrydes", "kan ikke angres", "geri alınamaz", "geri alamazsınız", "kalıcı olarak",
        "нельзя отменить", "навсегда", "безвозвратно", "не можна скасувати", "назавжди", "元に戻せません", "元に戻すことはできません", "取り消すことはできません", "取り消せません", "完全に削除", "되돌릴 수 없", "영구", "无法撤消", "無法復原", "永久删除", "永久刪除", "لا يمكن التراجع", "لا يمكنك التراجع", "نهائيا",
        "पूर्ववत नहीं", "हमेशा के लिए", "tidak dapat diurungkan", "secara permanen", "không thể hoàn tác", "vĩnh viễn").map(Gate::plain)
}
