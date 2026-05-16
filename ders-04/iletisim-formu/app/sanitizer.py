import nh3


def metin_temizle(girdi: str) -> str:
    """
    Kullanıcıdan gelen düz metin girdisini temizler.
    Tüm HTML etiketlerini kaldırır — XSS koruması.

    nh3.clean() varsayılan olarak güvenli HTML etiketlerine izin verir.
    tags=set() ile HİÇBİR etikete izin vermiyoruz — sadece düz metin kalır.
    """
    return nh3.clean(girdi, tags=set())


def html_temizle(girdi: str) -> str:
    """
    Kullanıcıdan gelen HTML içeriğini temizler.
    Sadece güvenli etiketlere izin verir.

    Bu fonksiyon, kullanıcıların sınırlı HTML yazmasına izin vermek
    istediğimizde kullanılır (örn: bold, italic, link).
    """
    return nh3.clean(
        girdi,
        tags={"p", "b", "i", "em", "strong", "a", "br"},
        attributes={"a": {"href"}},
    )