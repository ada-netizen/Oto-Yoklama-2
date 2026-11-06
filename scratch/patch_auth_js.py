with open("frontend/js/auth.js", "r", encoding="utf-8") as f:
    content = f.read()

old_kurulum_kontrol = '''            // 1. Kurulum durumu kontrolü
            const durumRes = await fetch(`${window.API || ''}/auth/kurulum-durumu`);
            const durum = await durumRes.json();

            if (!durum.kurulu) {
                // Henüz süper yönetici atanmamış -> İlk Kurulum Sihirbazını Aç
                await authIlkKurulumModaliGoster();
                return;
            }'''

new_kurulum_kontrol = '''            // 1. Kurulum durumu kontrolü
            const durumRes = await fetch(`${window.API || ''}/auth/kurulum-durumu`);
            const durum = await durumRes.json();

            // Sunucu etiketini güncelle
            const baglantiEtiketi = document.getElementById('auth_baglanti_etiketi');
            if (baglantiEtiketi) {
                const host = window.location.host;
                if (!host || host.startsWith('127.0.0.1') || host.startsWith('localhost')) {
                    baglantiEtiketi.textContent = '🏢 Ana Bilgisayar (Yerel)';
                } else {
                    baglantiEtiketi.textContent = `💻 Sunucu: ${host}`;
                }
            }

            if (!durum.kurulu) {
                if (window.location.search.includes('baglanti_ara=1')) {
                    authSunucuAyariGoster("Ağdaki Ana Bilgisayar otomatik bulunamadı. Lütfen ana bilgisayarın açık ve aynı ağda olduğundan emin olun veya bağlantı adresini girin:");
                    return;
                }
                // Henüz süper yönetici atanmamış -> İlk Kurulum Sihirbazını Aç
                await authIlkKurulumModaliGoster();
                return;
            }'''

assert old_kurulum_kontrol in content, "old_kurulum_kontrol not found"
content = content.replace(old_kurulum_kontrol, new_kurulum_kontrol, 1)

old_ilk_kurulum = '''    async function authIlkKurulumModaliGoster() {
        const overlay = document.getElementById('modal_auth_overlay');
        const girisKarti = document.getElementById('auth_giris_karti');
        const kurulumKarti = document.getElementById('auth_kurulum_karti');
        const personelSelect = document.getElementById('kurulum_personel_sec');

        if (girisKarti) girisKarti.style.display = 'none';
        if (kurulumKarti) kurulumKarti.style.display = 'flex';
        if (overlay) overlay.style.display = 'flex';'''

new_ilk_kurulum = '''    async function authIlkKurulumModaliGoster() {
        const overlay = document.getElementById('modal_auth_overlay');
        const girisKarti = document.getElementById('auth_giris_karti');
        const kurulumKarti = document.getElementById('auth_kurulum_karti');
        const baglantiKarti = document.getElementById('auth_baglanti_karti');
        const personelSelect = document.getElementById('kurulum_personel_sec');

        if (girisKarti) girisKarti.style.display = 'none';
        if (baglantiKarti) baglantiKarti.style.display = 'none';
        if (kurulumKarti) kurulumKarti.style.display = 'flex';
        if (overlay) overlay.style.display = 'flex';'''

assert old_ilk_kurulum in content, "old_ilk_kurulum not found"
content = content.replace(old_ilk_kurulum, new_ilk_kurulum, 1)

old_giris_modali = '''    function authGirisModaliGoster() {
        tokenTemizle();
        const overlay = document.getElementById('modal_auth_overlay');
        const girisKarti = document.getElementById('auth_giris_karti');
        const kurulumKarti = document.getElementById('auth_kurulum_karti');
        const sidebarCard = document.getElementById('sidebar_user_card');

        if (sidebarCard) sidebarCard.style.display = 'none';
        if (kurulumKarti) kurulumKarti.style.display = 'none';
        if (girisKarti) girisKarti.style.display = 'flex';
        if (overlay) overlay.style.display = 'flex';'''

new_giris_modali = '''    function authGirisModaliGoster() {
        tokenTemizle();
        const overlay = document.getElementById('modal_auth_overlay');
        const girisKarti = document.getElementById('auth_giris_karti');
        const kurulumKarti = document.getElementById('auth_kurulum_karti');
        const baglantiKarti = document.getElementById('auth_baglanti_karti');
        const sidebarCard = document.getElementById('sidebar_user_card');

        if (sidebarCard) sidebarCard.style.display = 'none';
        if (kurulumKarti) kurulumKarti.style.display = 'none';
        if (baglantiKarti) baglantiKarti.style.display = 'none';
        if (girisKarti) girisKarti.style.display = 'flex';
        if (overlay) overlay.style.display = 'flex';'''

assert old_giris_modali in content, "old_giris_modali not found"
content = content.replace(old_giris_modali, new_giris_modali, 1)

# Add new functions at the end of the IIFE
helper_funcs = '''
    // --- SUNUCU BAĞLANTISI & İSTEMCİ YAPILANDIRMASI ---
    window.authSunucuAyariGoster = async function (bilgiMesaji) {
        const overlay = document.getElementById('modal_auth_overlay');
        const girisKarti = document.getElementById('auth_giris_karti');
        const kurulumKarti = document.getElementById('auth_kurulum_karti');
        const baglantiKarti = document.getElementById('auth_baglanti_karti');
        const bilgiEl = document.getElementById('auth_baglanti_bilgi');
        const hataEl = document.getElementById('auth_baglanti_hata');
        const inputAdres = document.getElementById('baglanti_sunucu_adresi');

        if (girisKarti) girisKarti.style.display = 'none';
        if (kurulumKarti) kurulumKarti.style.display = 'none';
        if (baglantiKarti) baglantiKarti.style.display = 'flex';
        if (overlay) overlay.style.display = 'flex';

        if (hataEl) hataEl.style.display = 'none';
        if (bilgiEl) {
            if (bilgiMesaji) {
                bilgiEl.textContent = bilgiMesaji;
                bilgiEl.style.display = 'block';
            } else {
                bilgiEl.style.display = 'none';
            }
        }

        try {
            const res = await fetch(`${window.API || ''}/baglanti-ayarlari`);
            const data = await res.json();
            if (inputAdres && data && data.ayarlar) {
                inputAdres.value = data.ayarlar.sunucu_adresi || data.varsayilan_sunucu || '';
            }
        } catch (e) {
            if (inputAdres && !inputAdres.value) {
                inputAdres.value = window.location.origin;
            }
        }

        if (window.lucide && typeof lucide.createIcons === 'function') {
            lucide.createIcons();
        }
    };

    window.authSunucuBaglantiTestEt = async function () {
        const inputAdres = document.getElementById('baglanti_sunucu_adresi');
        const hataEl = document.getElementById('auth_baglanti_hata');
        const bilgiEl = document.getElementById('auth_baglanti_bilgi');
        const adres = (inputAdres?.value || '').trim();

        if (hataEl) hataEl.style.display = 'none';
        if (bilgiEl) bilgiEl.style.display = 'none';

        if (!adres) {
            hataGoster(hataEl, 'Lütfen bir sunucu adresi veya IP giriniz.');
            return;
        }

        try {
            const res = await fetch(`${window.API || ''}/baglanti-test-et`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ sunucu_adresi: adres })
            });
            const data = await res.json();
            if (data.basarili) {
                if (bilgiEl) {
                    bilgiEl.innerHTML = `<strong>Bağlantı Başarılı!</strong><br>${data.tam_adres} adresindeki Ana Bilgisayara erişildi. ${data.kurulu ? '(Süper Yönetici Kurulu)' : '(Kurulum Bekleniyor)'}`;
                    bilgiEl.style.display = 'block';
                }
                if (inputAdres) inputAdres.value = data.tam_adres;
            } else {
                hataGoster(hataEl, data.mesaj || 'Sunucuya ulaşılamadı.');
            }
        } catch (e) {
            hataGoster(hataEl, 'Bağlantı sınama hatası: ' + e);
        }
    };

    window.authSunucuBaglantiKaydet = async function (e) {
        if (e) e.preventDefault();
        const inputAdres = document.getElementById('baglanti_sunucu_adresi');
        const hataEl = document.getElementById('auth_baglanti_hata');
        const adres = (inputAdres?.value || '').trim();

        if (hataEl) hataEl.style.display = 'none';

        if (!adres) {
            hataGoster(hataEl, 'Lütfen bir sunucu adresi veya IP giriniz.');
            return;
        }

        try {
            const testRes = await fetch(`${window.API || ''}/baglanti-test-et`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ sunucu_adresi: adres })
            });
            const testData = await testRes.json();
            if (!testData.basarili) {
                hataGoster(hataEl, testData.mesaj || 'Sunucuya ulaşılamadı. Lütfen adresi kontrol edin.');
                return;
            }

            await fetch(`${window.API || ''}/baglanti-ayarlari`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ mod: 'istemci', sunucu_adresi: testData.tam_adres })
            });

            window.location.href = `${testData.tam_adres}/?t=${Date.now()}`;
        } catch (err) {
            hataGoster(hataEl, 'Kaydetme hatası: ' + err);
        }
    };

    window.authAnaBilgisayarOlarakKur = async function () {
        try {
            await fetch(`${window.API || ''}/baglanti-ayarlari`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ mod: 'sunucu', sunucu_adresi: '' })
            });
        } catch (e) {}
        await authIlkKurulumModaliGoster();
    };
'''

# Insert helper_funcs before the closing })(); of auth.js
assert "})();" in content, "})(); not found in auth.js"
idx = content.rfind("})();")
content = content[:idx] + helper_funcs + "\n" + content[idx:]

with open("frontend/js/auth.js", "w", encoding="utf-8", newline="\r\n") as f:
    f.write(content)

print("frontend/js/auth.js patched successfully")

