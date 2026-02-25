# app/services/relative_service.py
"""查询某人的所有亲属，按类别：祖先、后代、兄弟姐妹、伯叔姑姨、表亲堂亲、配偶及其血亲。
   祖先后代上下各最多 3 代，使用具体称呼：父亲、母亲、爷爷、奶奶、外公、外婆、曾祖父、曾祖母等；
   儿子、女儿、孙子、孙女、外孙、外孙女、曾孙、曾孙女等。
"""
from collections import deque
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.models import Person, Relationship
from app.models.person import Gender
from app.models.relationship import RelationType

MAX_GENERATIONS = 3
PARENT_TYPES = (RelationType.BIO_PARENT, RelationType.ADOPT_PARENT)


def _parent_ids(db: Session, person_id: int) -> set[int]:
    """某人作为子女时的父母 id（from=父母, to=本人）。"""
    rows = (
        db.query(Relationship.from_person_id)
        .filter(
            Relationship.to_person_id == person_id,
            Relationship.relation_type.in_(PARENT_TYPES),
        )
        .all()
    )
    return {r[0] for r in rows}


def _children_ids(db: Session, person_id: int) -> set[int]:
    """某人作为父母时的子女 id（from=本人, to=子女）。"""
    rows = (
        db.query(Relationship.to_person_id)
        .filter(
            Relationship.from_person_id == person_id,
            Relationship.relation_type.in_(PARENT_TYPES),
        )
        .all()
    )
    return {r[0] for r in rows}


def _sibling_ids(db: Session, person_id: int) -> set[int]:
    """与本人共享至少一位父母的兄弟姐妹 id。"""
    parent_ids = _parent_ids(db, person_id)
    if not parent_ids:
        return set()
    sibling_ids = set()
    for pid in parent_ids:
        sibling_ids |= _children_ids(db, pid)
    sibling_ids.discard(person_id)
    return sibling_ids


def _spouse_ids(db: Session, person_id: int) -> set[int]:
    """配偶 id。"""
    rows = (
        db.query(Relationship.from_person_id, Relationship.to_person_id)
        .filter(
            Relationship.relation_type == RelationType.SPOUSE,
            or_(
                Relationship.from_person_id == person_id,
                Relationship.to_person_id == person_id,
            ),
        )
        .all()
    )
    ids = set()
    for a, b in rows:
        ids.add(a)
        ids.add(b)
    ids.discard(person_id)
    return ids


def _person_by_id(db: Session, pid: int) -> Person | None:
    return db.query(Person).filter(Person.id == pid).first()


def _is_male(p: Person | None) -> bool:
    return p is not None and p.gender == Gender.MALE


def _is_female(p: Person | None) -> bool:
    return p is not None and p.gender == Gender.FEMALE


def _sibling_label(me: Person, sibling: Person) -> str:
    """
    根据本人与兄弟姐妹的出生日期、性别确定具体称呼。
    出生日期相同按空值处理；都不空为哥哥/弟弟/姐姐/妹妹；年龄空为兄弟/姐妹；性别空为哥姐/弟妹；都空为兄弟姐妹。
    """
    my_birth = me.birth_date
    sib_birth = sibling.birth_date
    sib_gender = sibling.gender

    # 出生日期相同按空值处理
    if my_birth is not None and sib_birth is not None and my_birth == sib_birth:
        sib_birth = None

    age_known = (
        my_birth is not None
        and sib_birth is not None
        and my_birth != sib_birth
    )
    gender_known = sib_gender in (Gender.MALE, Gender.FEMALE)

    if age_known and gender_known:
        older = sib_birth < my_birth  # 对方出生更早 = 对方是哥/姐
        if sib_gender == Gender.MALE:
            return "哥哥" if older else "弟弟"
        return "姐姐" if older else "妹妹"

    if not age_known and gender_known:
        return "兄弟" if sib_gender == Gender.MALE else "姐妹"

    if not gender_known and age_known:
        older = sib_birth < my_birth
        return "哥姐" if older else "弟妹"

    return "兄弟姐妹"


def _sibling_spouse_label(sibling_relation_label: str, spouse: Person) -> str:
    """兄弟姐妹的配偶称呼：嫂子、弟媳、姐夫、妹夫等。"""
    if _is_female(spouse):
        if sibling_relation_label == "哥哥":
            return "嫂子"
        if sibling_relation_label == "弟弟":
            return "弟媳"
        if sibling_relation_label == "兄弟":
            return "嫂子弟媳"
    if _is_male(spouse):
        if sibling_relation_label == "姐姐":
            return "姐夫"
        if sibling_relation_label == "妹妹":
            return "妹夫"
        if sibling_relation_label == "姐妹":
            return "姐夫妹夫"
    # 哥姐/弟妹/兄弟姐妹 或 性别未知
    return "兄弟姐妹的配偶"


def _uncle_aunt_spouse_label(uncle_aunt_relation_label: str, spouse: Person) -> str:
    """伯叔姑姨的配偶称呼：伯母、婶婶、姑父、舅妈、姨夫等。"""
    if _is_female(spouse):
        if uncle_aunt_relation_label == "伯伯":
            return "伯母"
        if uncle_aunt_relation_label == "叔叔":
            return "婶婶"
        if uncle_aunt_relation_label == "舅舅":
            return "舅妈"  # 或妗妗
        if uncle_aunt_relation_label == "伯叔":
            return "伯母或婶婶"
    if _is_male(spouse):
        if uncle_aunt_relation_label == "姑姑":
            return "姑父"
        if uncle_aunt_relation_label == "姨姨":
            return "姨夫"
        if uncle_aunt_relation_label == "舅姨":
            return "舅姨夫"
    return "伯叔姑姨的配偶"


def _cousin_label(me: Person, cousin: Person, is_father_side: bool) -> str:
    """
    表亲堂亲具体称呼：父系为堂（堂哥、堂弟、堂姐、堂妹），母系为表（表哥、表弟、表姐、表妹）。
    按年龄、性别细分；出生日期相同按空值处理；都空为堂亲/表亲。
    """
    prefix = "堂" if is_father_side else "表"
    my_birth = me.birth_date
    c_birth = cousin.birth_date
    c_gender = cousin.gender

    if my_birth is not None and c_birth is not None and my_birth == c_birth:
        c_birth = None

    age_known = my_birth is not None and c_birth is not None and my_birth != c_birth
    gender_known = c_gender in (Gender.MALE, Gender.FEMALE)

    if age_known and gender_known:
        older = c_birth < my_birth
        if c_gender == Gender.MALE:
            return f"{prefix}哥" if older else f"{prefix}弟"
        return f"{prefix}姐" if older else f"{prefix}妹"

    if not age_known and gender_known:
        return f"{prefix}兄弟" if c_gender == Gender.MALE else f"{prefix}姐妹"

    if not gender_known and age_known:
        older = c_birth < my_birth
        return f"{prefix}哥姐" if older else f"{prefix}弟妹"

    return f"{prefix}亲"


def _cousin_spouse_label(cousin_relation_label: str, spouse: Person) -> str:
    """表亲堂亲的配偶：堂嫂、堂弟媳、堂姐夫、堂妹夫、表嫂、表弟媳、表姐夫、表妹夫等。"""
    if _is_female(spouse):
        if cousin_relation_label == "堂哥":
            return "堂嫂"
        if cousin_relation_label == "堂弟":
            return "堂弟媳"
        if cousin_relation_label == "表哥":
            return "表嫂"
        if cousin_relation_label == "表弟":
            return "表弟媳"
        if cousin_relation_label in ("堂兄弟", "表兄弟"):
            return "堂嫂" if "堂" in cousin_relation_label else "表嫂"
    if _is_male(spouse):
        if cousin_relation_label == "堂姐":
            return "堂姐夫"
        if cousin_relation_label == "堂妹":
            return "堂妹夫"
        if cousin_relation_label == "表姐":
            return "表姐夫"
        if cousin_relation_label == "表妹":
            return "表妹夫"
        if cousin_relation_label in ("堂姐妹", "表姐妹"):
            return "堂姐夫" if "堂" in cousin_relation_label else "表姐夫"
    return f"{cousin_relation_label}的配偶"


def _nephew_niece_child_label(parent_relation_label: str, child: Person) -> str:
    """侄子/外甥的子女：侄孙、侄孙女、侄外孙、侄外孙女、甥孙、甥孙女、甥外孙、甥外孙女。"""
    if parent_relation_label == "侄子":
        return "侄孙" if _is_male(child) else "侄孙女"
    if parent_relation_label == "侄女":
        return "侄外孙" if _is_male(child) else "侄外孙女"
    if parent_relation_label == "外甥":
        return "甥孙" if _is_male(child) else "甥孙女"
    if parent_relation_label == "外甥女":
        return "甥外孙" if _is_male(child) else "甥外孙女"
    return "侄子外甥的子女"


def _nephew_niece_child_spouse_label(grandchild_relation_label: str, spouse: Person) -> str:
    """侄子/外甥的子女的配偶：侄孙媳妇、侄孙女婿、甥孙媳妇、甥孙女婿等（依该子女的称呼+配偶性别）。"""
    if _is_female(spouse):
        if grandchild_relation_label == "侄孙":
            return "侄孙媳妇"
        if grandchild_relation_label == "侄外孙":
            return "侄外孙媳妇"
        if grandchild_relation_label == "甥孙":
            return "甥孙媳妇"
        if grandchild_relation_label == "甥外孙":
            return "甥外孙媳妇"
    if _is_male(spouse):
        if grandchild_relation_label == "侄孙女":
            return "侄孙女婿"
        if grandchild_relation_label == "侄外孙女":
            return "侄外孙女婿"
        if grandchild_relation_label == "甥孙女":
            return "甥孙女婿"
        if grandchild_relation_label == "甥外孙女":
            return "甥外孙女婿"
    return f"{grandchild_relation_label}的配偶"


def _grandparent_sibling_label(grandparent: Person, sibling: Person, is_paternal: bool) -> str:
    """
    祖辈的兄弟姐妹：从「侄子/外甥的子女」（侄孙、甥孙等）的视角看「我」的称呼。
    父系祖辈（爷爷/奶奶）的兄弟 → 伯公/叔公，姐妹 → 姑婆；
    母系祖辈（外公/外婆）的兄弟 → 舅公，姐妹 → 姨婆。兄弟按长幼分伯/叔。
    """
    if is_paternal:
        if _is_male(sibling):
            if (
                grandparent.birth_date is not None
                and sibling.birth_date is not None
                and grandparent.birth_date != sibling.birth_date
            ):
                return "伯公" if sibling.birth_date < grandparent.birth_date else "叔公"
            return "伯公或叔公"
        if _is_female(sibling):
            return "姑婆"
        return "伯公姑婆"
    # 母系
    if _is_male(sibling):
        return "舅公"
    if _is_female(sibling):
        return "姨婆"
    return "舅公姨婆"


def _grandparent_sibling_spouse_label(relation_label: str, spouse: Person) -> str:
    """祖辈的兄弟姐妹的配偶：伯婆、叔婆、姑公、舅婆、姨公等。"""
    if _is_female(spouse):
        if relation_label in ("伯公", "伯公或叔公"):
            return "伯婆"
        if relation_label == "叔公":
            return "叔婆"
        if relation_label == "舅公":
            return "舅婆"
    if _is_male(spouse):
        if relation_label == "姑婆":
            return "姑公"
        if relation_label == "姨婆":
            return "姨公"
    return f"{relation_label}的配偶"


def _nephew_niece_spouse_label(relation_label: str, spouse: Person) -> str:
    """兄弟姐妹的子女的配偶：侄媳妇、侄女婿、外甥媳妇、外甥女婿等。"""
    if _is_female(spouse):
        if relation_label == "侄子":
            return "侄媳妇"
        if relation_label == "外甥":
            return "外甥媳妇"
    if _is_male(spouse):
        if relation_label == "侄女":
            return "侄女婿"
        if relation_label == "外甥女":
            return "外甥女婿"
    return "兄弟姐妹子女的配偶"


def _uncle_aunt_label(parent: Person, uncle_aunt: Person) -> str:
    """
    伯叔姑姨具体称呼：父系 → 伯伯、叔叔、姑姑；母系 → 舅舅、姨姨。
    父系兄弟按出生日期分长幼：早于父亲为伯，晚为叔；日期不明统称伯叔。
    """
    if _is_male(parent):
        # 父系
        if _is_male(uncle_aunt):
            if (
                parent.birth_date is not None
                and uncle_aunt.birth_date is not None
                and parent.birth_date != uncle_aunt.birth_date
            ):
                return "伯伯" if uncle_aunt.birth_date < parent.birth_date else "叔叔"
            return "伯叔"
        if _is_female(uncle_aunt):
            return "姑姑"
        return "伯叔姑"
    if _is_female(parent):
        # 母系
        if _is_male(uncle_aunt):
            return "舅舅"
        if _is_female(uncle_aunt):
            return "姨姨"
        return "舅姨"
    return "伯叔姑姨"


def _ancestor_paths(db: Session, person_id: int) -> list[tuple[int, list[int]]]:
    """(ancestor_id, path) 列表，path 从本人的直接父母到该祖先，长度 1~MAX_GENERATIONS。"""
    result = []
    seen = {person_id}
    # queue: (current_ancestor_id, path_from_me_to_this_ancestor)
    queue = deque((pid, [pid]) for pid in _parent_ids(db, person_id))
    while queue:
        aid, path = queue.popleft()
        if aid in seen:
            continue
        seen.add(aid)
        result.append((aid, path))
        if len(path) >= MAX_GENERATIONS:
            continue
        for grand in _parent_ids(db, aid):
            if grand not in seen:
                queue.append((grand, path + [grand]))
    return result


def _descendant_paths(db: Session, person_id: int) -> list[tuple[int, list[int]]]:
    """(descendant_id, path) 列表，path 从本人的直接子女到该后代，长度 1~MAX_GENERATIONS。"""
    result = []
    seen = {person_id}
    queue = deque((did, [did]) for did in _children_ids(db, person_id))
    while queue:
        did, path = queue.popleft()
        if did in seen:
            continue
        seen.add(did)
        result.append((did, path))
        if len(path) >= MAX_GENERATIONS:
            continue
        for grand in _children_ids(db, did):
            if grand not in seen:
                queue.append((grand, path + [grand]))
    return result


def _ancestor_label(db: Session, path: list[int]) -> str:
    """根据祖先路径和性别得到具体称呼。path[0]=父母, path[1]=祖辈, path[2]=曾祖辈。"""
    if not path:
        return "祖先"
    depth = len(path)
    me_parent = _person_by_id(db, path[0])
    if depth == 1:
        if _is_male(me_parent):
            return "父亲"
        if _is_female(me_parent):
            return "母亲"
        return "父母辈"
    if depth == 2:
        grand = _person_by_id(db, path[1])
        if _is_male(me_parent):
            return "爷爷" if _is_male(grand) else "奶奶"
        if _is_female(me_parent):
            return "外公" if _is_male(grand) else "外婆"
        return "爷爷" if _is_male(grand) else "奶奶"
    if depth == 3:
        great = _person_by_id(db, path[2])
        if _is_female(me_parent):
            return "外曾祖父" if _is_male(great) else "外曾祖母"
        return "曾祖父" if _is_male(great) else "曾祖母"
    return "祖先"


def _descendant_label(db: Session, path: list[int]) -> str:
    """根据后代路径和性别得到具体称呼。path[0]=子女, path[1]=孙辈, path[2]=曾孙辈。"""
    if not path:
        return "后代"
    depth = len(path)
    my_child = _person_by_id(db, path[0])
    if depth == 1:
        if _is_male(my_child):
            return "儿子"
        if _is_female(my_child):
            return "女儿"
        return "子女"
    if depth == 2:
        grand = _person_by_id(db, path[1])
        if _is_male(my_child):
            return "孙子" if _is_male(grand) else "孙女"
        if _is_female(my_child):
            return "外孙" if _is_male(grand) else "外孙女"
        return "孙辈"
    if depth == 3:
        great = _person_by_id(db, path[2])
        if _is_female(my_child):
            return "外曾孙" if _is_male(great) else "外曾孙女"
        return "曾孙" if _is_male(great) else "曾孙女"
    return "后代"


def _descendant_spouse_label(descendant_relation_label: str, spouse: Person) -> str:
    """后代的配偶称呼：儿媳妇、女婿、孙媳妇、孙女婿、外孙媳妇、外孙女婿等。"""
    if _is_female(spouse):
        if descendant_relation_label == "儿子":
            return "儿媳妇"
        if descendant_relation_label == "孙子":
            return "孙媳妇"
        if descendant_relation_label == "外孙":
            return "外孙媳妇"
        if descendant_relation_label == "曾孙":
            return "曾孙媳妇"
        if descendant_relation_label == "外曾孙":
            return "外曾孙媳妇"
    if _is_male(spouse):
        if descendant_relation_label == "女儿":
            return "女婿"
        if descendant_relation_label == "孙女":
            return "孙女婿"
        if descendant_relation_label == "外孙女":
            return "外孙女婿"
        if descendant_relation_label == "曾孙女":
            return "曾孙女婿"
        if descendant_relation_label == "外曾孙女":
            return "外曾孙女婿"
    return "后代的配偶"


def get_relatives_by_category(db: Session, person_id: int) -> dict:
    """
    返回按类别整理好的亲属结构。祖先后代最多上下各 3 代，使用具体称呼。
    """
    person = _person_by_id(db, person_id)
    if not person:
        return {
            "ancestors": [],
            "descendants": [],
            "siblings": [],
            "sibling_children": [],
            "nephew_niece_children": [],
            "grandparent_siblings": [],
            "uncles_aunts": [],
            "cousins": [],
            "spouse_and_blood": [],
        }

    seen = {person_id}
    categories = {
        "ancestors": [],
        "descendants": [],
        "siblings": [],
        "sibling_children": [],
        "nephew_niece_children": [],
        "grandparent_siblings": [],
        "uncles_aunts": [],
        "cousins": [],
        "spouse_and_blood": [],
    }

    def add(cat: str, pid: int, label: str, is_spouse: bool = False) -> bool:
        if pid in seen:
            return False
        p = _person_by_id(db, pid)
        if not p:
            return False
        seen.add(pid)
        categories[cat].append({"person": p, "relation_label": label, "is_spouse": is_spouse})
        return True

    # 1) 配偶
    for sid in _spouse_ids(db, person_id):
        add("spouse_and_blood", sid, "配偶")

    # 2) 祖先（上最多 3 代，具体称呼）；每人后紧跟其配偶。若配偶本人也是我的祖先（如父母中的另一方），用正确称呼父亲/母亲，不显示为「XXX的配偶」
    ancestor_paths_list = _ancestor_paths(db, person_id)
    ancestor_path_by_id = {aid: path for aid, path in ancestor_paths_list}
    for aid, path in ancestor_paths_list:
        if add("ancestors", aid, _ancestor_label(db, path)):
            anc = _person_by_id(db, aid)
            if anc:
                for sid in _spouse_ids(db, aid):
                    if sid in ancestor_path_by_id:
                        add("ancestors", sid, _ancestor_label(db, ancestor_path_by_id[sid]), is_spouse=False)
                    else:
                        add("ancestors", sid, f"{anc.name}的配偶", is_spouse=True)

    # 3) 后代（下最多 3 代，具体称呼）；每人后紧跟其配偶，用具体称呼：儿媳妇、女婿、孙媳妇、孙女婿等；若配偶也是我的后代则用其正确称呼
    descendant_paths_list = _descendant_paths(db, person_id)
    descendant_path_by_id = {did: path for did, path in descendant_paths_list}
    for did, path in descendant_paths_list:
        desc_label = _descendant_label(db, path)
        if add("descendants", did, desc_label):
            desc = _person_by_id(db, did)
            if desc:
                for sid in _spouse_ids(db, did):
                    spouse_p = _person_by_id(db, sid)
                    if not spouse_p:
                        continue
                    if sid in descendant_path_by_id:
                        add("descendants", sid, _descendant_label(db, descendant_path_by_id[sid]), is_spouse=False)
                    else:
                        add("descendants", sid, _descendant_spouse_label(desc_label, spouse_p), is_spouse=True)

    # 4) 兄弟姐妹（按出生日期与性别显示具体称呼）；每人后紧跟其配偶（嫂子、弟媳、姐夫、妹夫等）
    for sid in _sibling_ids(db, person_id):
        sib = _person_by_id(db, sid)
        if sib:
            label = _sibling_label(person, sib)
            if add("siblings", sid, label):
                for spouse_id in _spouse_ids(db, sid):
                    spouse_p = _person_by_id(db, spouse_id)
                    if spouse_p:
                        add("siblings", spouse_id, _sibling_spouse_label(label, spouse_p), is_spouse=True)

    # 4b) 兄弟姐妹的子女：侄子、侄女、外甥、外甥女；每人后紧跟其配偶（侄媳妇、侄女婿、外甥媳妇、外甥女婿等）
    sibling_ids_set = _sibling_ids(db, person_id)
    for sib_id in sibling_ids_set:
        sib = _person_by_id(db, sib_id)
        for cid in _children_ids(db, sib_id):
            if cid in seen:
                continue
            child = _person_by_id(db, cid)
            if not child:
                continue
            if _is_male(sib):
                label = "侄子" if _is_male(child) else "侄女"
            else:
                label = "外甥" if _is_male(child) else "外甥女"
            if add("sibling_children", cid, label):
                for spouse_id in _spouse_ids(db, cid):
                    spouse_p = _person_by_id(db, spouse_id)
                    if spouse_p:
                        add("sibling_children", spouse_id, _nephew_niece_spouse_label(label, spouse_p), is_spouse=True)
                # 侄子/外甥的子女：侄孙、侄孙女、甥孙、甥孙女等；每人后紧跟其配偶
                for gcid in _children_ids(db, cid):
                    if gcid == person_id:
                        continue
                    grandchild_p = _person_by_id(db, gcid)
                    if grandchild_p:
                        gclabel = _nephew_niece_child_label(label, grandchild_p)
                        if add("nephew_niece_children", gcid, gclabel):
                            for spouse_id in _spouse_ids(db, gcid):
                                spouse_p = _person_by_id(db, spouse_id)
                                if spouse_p:
                                    add("nephew_niece_children", spouse_id, _nephew_niece_child_spouse_label(gclabel, spouse_p), is_spouse=True)

    # 4c) 祖辈的兄弟姐妹（伯公、叔公、姑婆、舅公、姨婆）：这样「侄子/外甥的子女」看自己亲属时能看到「我」
    for aid, path in ancestor_paths_list:
        if len(path) != 2:
            continue
        grandparent_p = _person_by_id(db, aid)
        if not grandparent_p:
            continue
        parent_p = _person_by_id(db, path[0])
        is_paternal = _is_male(parent_p) if parent_p else True
        for sib_id in _sibling_ids(db, aid):
            if sib_id == person_id:
                continue
            sib_p = _person_by_id(db, sib_id)
            if sib_p:
                label = _grandparent_sibling_label(grandparent_p, sib_p, is_paternal)
                if add("grandparent_siblings", sib_id, label):
                    for spouse_id in _spouse_ids(db, sib_id):
                        spouse_p = _person_by_id(db, spouse_id)
                        if spouse_p:
                            add("grandparent_siblings", spouse_id, _grandparent_sibling_spouse_label(label, spouse_p), is_spouse=True)

    # 5) 伯叔姑姨（父母的兄弟姐妹）：按父系/母系显示 伯伯、叔叔、姑姑、舅舅、姨姨；每人后紧跟其配偶（伯母、婶婶、姑父、舅妈、姨夫等）
    parent_ids = _parent_ids(db, person_id)
    for pid in sorted(parent_ids):
        parent_p = _person_by_id(db, pid)
        if not parent_p:
            continue
        for uid in _sibling_ids(db, pid):
            if uid in parent_ids or uid == person_id:
                continue
            uncle_p = _person_by_id(db, uid)
            if uncle_p:
                label = _uncle_aunt_label(parent_p, uncle_p)
                if add("uncles_aunts", uid, label):
                    for spouse_id in _spouse_ids(db, uid):
                        spouse_p = _person_by_id(db, spouse_id)
                        if spouse_p:
                            add("uncles_aunts", spouse_id, _uncle_aunt_spouse_label(label, spouse_p), is_spouse=True)

    # 6) 表亲堂亲（伯叔姑姨的子女）：父系为堂（堂哥、堂弟、堂姐、堂妹），母系为表（表哥、表弟、表姐、表妹）；按年龄、性别细分；每人后紧跟其配偶（堂嫂、表姐夫等）
    for pid in sorted(parent_ids):
        parent_p = _person_by_id(db, pid)
        if not parent_p:
            continue
        is_father_side = _is_male(parent_p)
        for uid in _sibling_ids(db, pid):
            if uid in parent_ids or uid == person_id:
                continue
            for cid in _children_ids(db, uid):
                if cid == person_id:
                    continue
                cousin_p = _person_by_id(db, cid)
                if cousin_p:
                    label = _cousin_label(person, cousin_p, is_father_side)
                    if add("cousins", cid, label):
                        for spouse_id in _spouse_ids(db, cid):
                            spouse_p = _person_by_id(db, spouse_id)
                            if spouse_p:
                                add("cousins", spouse_id, _cousin_spouse_label(label, spouse_p), is_spouse=True)

    # 7) 配偶及其血亲
    spouse_ids = _spouse_ids(db, person_id)
    for sid in spouse_ids:
        for pid in _parent_ids(db, sid):
            add("spouse_and_blood", pid, "配偶的父母")
        for cid in _children_ids(db, sid):
            add("spouse_and_blood", cid, "配偶的子女")
        for sib_id in _sibling_ids(db, sid):
            add("spouse_and_blood", sib_id, "配偶的兄弟姐妹")

    return categories
