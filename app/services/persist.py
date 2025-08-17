
from typing import List, Dict, Tuple
from sqlalchemy.orm import Session
from app.models import Store, Promotion

def upsert_data(session: Session, payload: List[Dict]):
    """
    Synchronizuje promocje per sklep: aktualizuje/wstawia te z bieżącego scrapu
    oraz usuwa z bazy pozycje, których już nie ma na stronie (tylko aktualne zostają).
    Zwraca te same statystyki co wcześniej, żeby nie psuć istniejącego API.
    """
    inserted_stores = 0
    updated_stores = 0
    inserted_promotions = 0
    skipped_promotions = 0
    # wewnętrznie policzymy kasowania, ale nie zwrócimy (nie zmieniamy API)
    deleted_promotions = 0

    def key_for(p: Dict) -> Tuple[str, str, str]:
        # klucz zgodny z ograniczeniem unikalności (name + ceny)
        name = (p.get("name") or "").strip()
        promo_price = (p.get("promo_price") or "").replace("\xa0", " ").strip()
        original_price = (p.get("original_price") or "").replace("\xa0", " ").strip()
        return (name, promo_price, original_price)

    for item in payload:
        store_data = item["store"]
        rating = item.get("rating", {}) or {}
        products = item.get("promotions", []) or []

        # === STORE: upsert ===
        store = session.query(Store).filter(Store.url == store_data["url"]).one_or_none()
        if store is None:
            store = Store(
                name=store_data.get("name", ""),
                url=store_data["url"],
                img=store_data.get("img", ""),
                fee=store_data.get("fee", ""),
                eta=store_data.get("eta", ""),
                tag=store_data.get("tag", ""),
                provider=store_data.get("provider", ""),
                rating_score=rating.get("score", -1.0),
                rating_count=rating.get("count", "0"),
            )
            session.add(store)
            session.flush()
            inserted_stores += 1
        else:
            before = (
                store.name, store.img, store.fee, store.eta, store.tag,
                store.rating_score, store.rating_count
            )
            store.name = store_data.get("name", store.name)
            store.img = store_data.get("img", store.img)
            store.fee = store_data.get("fee", store.fee)
            store.eta = store_data.get("eta", store.eta)
            store.tag = store_data.get("tag", store.tag)
            store.rating_score = rating.get("score", store.rating_score)
            store.rating_count = rating.get("count", store.rating_count)
            after = (
                store.name, store.img, store.fee, store.eta, store.tag,
                store.rating_score, store.rating_count
            )
            if before != after:
                updated_stores += 1

        # === PROMOTIONS: SYNC per store ===
        # 1) istniejące w DB
        existing = session.query(Promotion).filter(Promotion.store_id == store.id).all()
        existing_by_key = {
            (e.name or "", (e.promo_price or "").replace("\xa0", " ").strip(),
             (e.original_price or "").replace("\xa0", " ").strip()): e
            for e in existing
        }

        # 2) nowy zestaw z scrapu
        seen_keys = set()
        for p in products:
            k = key_for(p)
            seen_keys.add(k)
            current = existing_by_key.get(k)
            if current:
                # istnieje -> nadpisujemy pola, które mogły się zmienić
                changed = False
                new_desc = p.get("description") or ""
                new_promo = p.get("promotion") or ""
                new_img = p.get("image") or ""
                if current.description != new_desc:
                    current.description = new_desc; changed = True
                if current.promotion != new_promo:
                    current.promotion = new_promo; changed = True
                if current.image != new_img:
                    current.image = new_img; changed = True
                # opcjonalnie pole is_prime_only (jeśli jest w modelu)
                if hasattr(current, "is_prime_only"):
                    new_prime = bool(p.get("is_prime_only") or False)
                    if getattr(current, "is_prime_only") != new_prime:
                        setattr(current, "is_prime_only", new_prime); changed = True

                # ceny są częścią klucza – jeśli się zmienią, potraktujemy to jako nową pozycję,
                # a stara zostanie usunięta w kroku 3.
                if not changed:
                    skipped_promotions += 1
            else:
                # nowa pozycja
                promo = Promotion(
                    store_id=store.id,
                    name=p.get("name") or "",
                    description=p.get("description") or "",
                    promotion=p.get("promotion") or "",
                    promo_price=p.get("promo_price") or "",
                    original_price=p.get("original_price") or "",
                    image=p.get("image") or "",
                )
                # opcjonalne pole
                if hasattr(promo, "is_prime_only"):
                    setattr(promo, "is_prime_only", bool(p.get("is_prime_only") or False))
                session.add(promo)
                inserted_promotions += 1

        # 3) usuń to, czego już nie ma w nowym secie
        for k, obj in existing_by_key.items():
            if k not in seen_keys:
                session.delete(obj)
                deleted_promotions += 1

    session.commit()

    return {
        "inserted_stores": inserted_stores,
        "updated_stores": updated_stores,
        "inserted_promotions": inserted_promotions,
        "skipped_promotions": skipped_promotions,
    }
