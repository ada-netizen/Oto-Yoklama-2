with open("frontend/components/login_modal.html", "r", encoding="utf-8") as f:
    content = f.read()

old_footer = '''        <div style="background: var(--bg-main); padding: 12px 24px; text-align: center; font-size: 11.5px; color: var(--fg-sub); border-top: 1px solid var(--border);">
            <span>🔒 Okul Yerel Ağı İçi Güvenli Oturum</span>
        </div>'''

new_footer = '''        <div style="background: var(--bg-main); padding: 12px 20px; font-size: 11.5px; color: var(--fg-sub); border-top: 1px solid var(--border); display: flex; align-items: center; justify-content: space-between;">
            <span id="auth_baglanti_etiketi">🔒 Okul Yerel Ağı İçi Güvenli Oturum</span>
            <button type="button" onclick="authSunucuAyariGoster()" style="background: none; border: none; color: #0284c7; font-size: 11.5px; cursor: pointer; display: inline-flex; align-items: center; gap: 4px; padding: 2px 6px; border-radius: 4px; text-decoration: underline;" title="Ana Bilgisayar / Sunucu IP Ayarı">
                <i data-lucide="network" style="width: 12px; height: 12px;"></i> Sunucu Ayarı
            </button>
        </div>'''

assert old_footer in content, "old_footer not found"
content = content.replace(old_footer, new_footer, 1)

old_card_end = '''            <button type="submit" id="btn_kurulum_yap" class="btn" style="background: linear-gradient(135deg, #0284c7, #0369a1); color: white; height: 42px; font-size: 13.5px; font-weight: 700; border-radius: 8px; border: none; box-shadow: 0 4px 14px rgba(2, 132, 199, 0.35); cursor: pointer; margin-top: 6px; display: flex; align-items: center; justify-content: center; gap: 8px;">
                <i data-lucide="check-circle" height="16" width="16"></i> Süper Yöneticiyi Oluştur ve Başla
            </button>
        </form>
    </div>
</div>'''

new_card_end = '''            <button type="submit" id="btn_kurulum_yap" class="btn" style="background: linear-gradient(135deg, #0284c7, #0369a1); color: white; height: 42px; font-size: 13.5px; font-weight: 700; border-radius: 8px; border: none; box-shadow: 0 4px 14px rgba(2, 132, 199, 0.35); cursor: pointer; margin-top: 6px; display: flex; align-items: center; justify-content: center; gap: 8px;">
                <i data-lucide="check-circle" height="16" width="16"></i> Süper Yöneticiyi Oluştur ve Başla
            </button>
        </form>
    </div>

    <!-- SUNUCU BAĞLANTI & İSTEMCİ YAPILANDIRMA KARTI -->
    <div id="auth_baglanti_karti" style="display: none; flex-direction: column; width: 440px; max-width: 92vw; background: var(--bg-card); border: 1px solid var(--border); border-radius: 16px; box-shadow: 0 25px 60px rgba(0,0,0,0.5); overflow: hidden; animation: authFadeIn 0.3s ease;">
        <div style="background: linear-gradient(135deg, rgba(2, 132, 199, 0.15), rgba(99, 102, 241, 0.15)); padding: 24px 20px 18px 20px; text-align: center; border-bottom: 1px solid var(--border);">
            <div style="width: 50px; height: 50px; margin: 0 auto 10px auto; background: linear-gradient(135deg, #0284c7, #6366f1); border-radius: 12px; display: flex; align-items: center; justify-content: center; color: white; box-shadow: 0 8px 18px rgba(2, 132, 199, 0.35);">
                <i data-lucide="network" height="26" width="26"></i>
            </div>
            <h2 style="margin: 0; font-size: 17px; font-weight: 700; color: var(--fg-main);">ANA BİLGİSAYAR BAĞLANTISI</h2>
            <p style="margin: 5px 0 0 0; font-size: 12px; color: var(--fg-sub);">Kurum ağı üzerindeki ana bilgisayar bağlantı ayarları</p>
        </div>

        <div id="auth_baglanti_hata" style="display: none; margin: 14px 20px 0 20px; padding: 10px 12px; background: rgba(239, 68, 68, 0.12); border: 1px solid rgba(239, 68, 68, 0.3); border-radius: 8px; color: #ef4444; font-size: 12px; line-height: 1.4;"></div>
        <div id="auth_baglanti_bilgi" style="display: none; margin: 14px 20px 0 20px; padding: 10px 12px; background: rgba(16, 185, 129, 0.12); border: 1px solid rgba(16, 185, 129, 0.3); border-radius: 8px; color: #10b981; font-size: 12px; line-height: 1.4;"></div>

        <form id="form_baglanti" onsubmit="authSunucuBaglantiKaydet(event)" style="padding: 20px; display: flex; flex-direction: column; gap: 14px;">
            <div class="form-group" style="margin: 0;">
                <label style="display: block; font-size: 12px; font-weight: 600; color: var(--fg-sub); margin-bottom: 6px;">Ana Bilgisayar Adresi / IP</label>
                <div style="position: relative;">
                    <i data-lucide="server" style="position: absolute; left: 12px; top: 12px; width: 16px; height: 16px; color: var(--fg-sub);"></i>
                    <input type="text" id="baglanti_sunucu_adresi" class="form-control" placeholder="Örn: 192.168.1.35 veya http://192.168.1.35:8000" style="width: 100%; box-sizing: border-box; height: 40px; padding-left: 38px; border-radius: 8px; font-size: 13px;">
                </div>
                <span style="font-size: 11px; color: var(--fg-sub); margin-top: 5px; display: block;">Ana makinenin Yönetici Paneli Kurumsal Ağ bölümünde görünen adrestir.</span>
            </div>

            <div style="display: flex; gap: 8px; margin-top: 4px;">
                <button type="button" id="btn_baglanti_test" onclick="authSunucuBaglantiTestEt()" class="btn" style="flex: 1; background: var(--bg-main); border: 1px solid var(--border); color: var(--fg-main); height: 38px; font-size: 12.5px; font-weight: 600; border-radius: 8px; cursor: pointer; display: flex; align-items: center; justify-content: center; gap: 6px;">
                    <i data-lucide="activity" height="15" width="15"></i> Sına
                </button>
                <button type="submit" id="btn_baglanti_kaydet" class="btn" style="flex: 2; background: linear-gradient(135deg, #0284c7, #0369a1); color: white; height: 38px; font-size: 13px; font-weight: 700; border-radius: 8px; border: none; cursor: pointer; display: flex; align-items: center; justify-content: center; gap: 6px;">
                    <i data-lucide="save" height="15" width="15"></i> Kaydet ve Bağlan
                </button>
            </div>

            <div style="display: flex; justify-content: space-between; align-items: center; border-top: 1px solid var(--border); padding-top: 12px; margin-top: 6px; font-size: 11.5px;">
                <button type="button" onclick="authGirisModaliGoster()" style="background: none; border: none; color: var(--fg-sub); cursor: pointer; text-decoration: underline;">
                    ← Giriş Ekranına Dön
                </button>
                <button type="button" onclick="authAnaBilgisayarOlarakKur()" style="background: none; border: none; color: #0284c7; cursor: pointer; font-weight: 600;">
                    Bu Bilgisayarı Ana Bilgisayar Yap
                </button>
            </div>
        </form>
    </div>
</div>'''

assert old_card_end in content, "old_card_end not found"
content = content.replace(old_card_end, new_card_end, 1)

with open("frontend/components/login_modal.html", "w", encoding="utf-8", newline="\r\n") as f:
    f.write(content)

print("login_modal.html patched successfully")

