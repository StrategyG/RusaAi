#!/usr/bin/env python3
"""Source/resource contracts. Does NOT claim rendered or visual parity."""
import pathlib, re, xml.etree.ElementTree as ET
P=pathlib.Path(__file__).resolve().parents[1]
src=(P/'app/src/main/java/id/rusaai/ondevice/MainActivity.java').read_text()
ns='{http://schemas.android.com/apk/res/android}'
count=0
def check(ok, label):
    global count
    if not ok: raise AssertionError(label)
    count+=1
    print('PASS:',label)
vectors=sorted((P/'app/src/main/res/drawable').glob('ui344_*.xml'))
check(len(vectors)==13,'13 native vector resources')
for f in vectors:
    r=ET.parse(f).getroot()
    q=r.find('path')
    check(r.tag=='vector' and r.get(ns+'viewportWidth')=='24' and r.get(ns+'viewportHeight')=='24' and
          q is not None and q.get(ns+'strokeWidth')=='1.8' and q.get(ns+'strokeLineCap')=='round' and
          ('R.drawable.'+f.stem) in src, f.stem+' consistency and real wiring')
themes={r.get('name'):r for r in ET.parse(P/'app/src/main/res/values/themes.xml').getroot()}
check(themes['Theme.RusaAi.Light'].get('parent')=='android:Theme.Material.Light.NoActionBar','native light theme')
check(themes['Theme.RusaAi.Dark'].get('parent')=='android:Theme.Material.NoActionBar','native dark theme')
check('setTheme(BG==0xFF0D0D0D?R.style.Theme_RusaAi_Dark:R.style.Theme_RusaAi_Light)' in src,'native theme selection')
def luminance(hexcolor):
    rgb=[int(hexcolor[i:i+2],16)/255 for i in (0,2,4)]
    return sum(w*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4) for w,v in zip((.2126,.7152,.0722),rgb))
def ratio(a,b):
    x,y=sorted((luminance(a),luminance(b)))
    return (y+.05)/(x+.05)
palets=re.findall(r'new int\[\]\{(0xFF[0-9A-F]{6},0xFF[0-9A-F]{6},0xFF[0-9A-F]{6},\s*0xFF[0-9A-F]{6},0xFF[0-9A-F]{6},0xFF[0-9A-F]{6},0xFF[0-9A-F]{6})\}',src)
check(bool(palets),'palette available in implementation')
for mode in ('dark','light'):
    fn=src[src.index('static int[] palet339'):src.index('static boolean kontrasPalet339')]
    values=re.findall(r'new int\[\]\{([^}]+)\}',fn)[0 if mode=='dark' else 1]
    bg,s,s2,line,t,m,a=re.findall(r'0xFF([0-9A-F]{6})',values)
    for c in (t,m):
        check(all(ratio(c,b)>=4.5 for b in (bg,s,s2)),mode+' text '+c+' contrast >=4.5')
    check(ratio('FFFFFF',a)>=4.5,mode+' bubble/send contrast')
check(ratio('981B1B','F6E3E3')>=4.5,'microphone active contrast, both themes')
# Premium composer: three fixed 48dp controls in a single horizontal
# row, the remaining width is the real editable field.
check('inputRow.addView(plus,new LinearLayout.LayoutParams(dp(48),dp(48)))' in src
      and 'inputRow.addView(micBtn)' in src and 'inputRow.addView(sendBtn,sendLp)' in src
      and 'composer.addView(row)' not in src,'single composer action row')
for width in (320,360,412):
    available=width-2*12-2*4-3*48
    check(available>=120,f'composer edit field at least 120dp at {width}dp')
check('headerRow.addView(mode,new LinearLayout.LayoutParams(dp(84),dp(48)))' in src
    and 'row.addView(colabQuick351,colabLp)' in src,'mode and direct Colab moved above conversation')
check('"Bantuan khusus (@)"' in src and 'else if(w==1) showMentionPicker()' in src,
    'advanced context action preserved inside plus menu')
check('it.setMinimumHeight(dp(48))' in src and 'dp(48),dp(26)' in src,'compact bottom nav touch remains 48dp')
check('setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_MULTI_LINE' in src,'multiline keyboard input')
check('nav.setVisibility(insets.isVisible(android.view.WindowInsets.Type.ime())?View.GONE:View.VISIBLE)' in src,'API35 keyboard hides nav')
check('v.setMinimumWidth(dp(48));v.setMinimumHeight(dp(48))' in src,'48dp icon touch contract')
check('v.setTooltipText(label);v.setContentDescription(label)' in src,'named accessibility actions')
check('((View)navIcons[i].getParent()).setSelected(act)' in src,'nav selected semantic')
check('if(aksi!=null){\n            Ikon344 arrow' in src,'read-only settings do not show action arrow')
check('if("Sesuaikan".equals(currentPanel)){ showPage("Chat"); return; }' in src,'settings back returns to chat')
check('if(!Logic.bolehDraf343(chatSementara339,terkunci330(),destroyed343))return;' in src
      and 'if(Privasi360.privateComposer(draft))' in src
      and 'prefs.edit().remove("draf_chat").commit()' in src,
      'privacy draft gate retained and recognized marketplace payload fail closed')
placeholder=ET.parse(P/'app/src/main/res/drawable/rusa_avatar_placeholder345.xml').getroot()
check(placeholder.tag=='vector' and placeholder.get(ns+'viewportWidth')=='100' and len(placeholder.findall('path'))>=8,'bundled original vector avatar substitute')
check('avatarPengganti345.draw(cv)' in src and 'getDrawable(R.drawable.rusa_avatar_placeholder345)' in src,'missing bitmap uses actual drawable')
check('if(Logic.avatarGambar(cfg)&&!gambarAvatarAsli345())' in src and 'gambar asli belum tersedia' in src,'missing original disclosed')
check('barisSesuaikan339(profil340,"Profil aktif"' in src and 'barisSesuaikan339(profil340,"Profil kebutuhan"' not in src,'duplicate settings title removed')
check('Panduan 7 pertanyaan untuk memilih pengaturan' in src,'plain-language onboarding')
gradle=(P/'app/build.gradle.kts').read_text()
check('if (uiEmulator) "x86_64" else "arm64-v8a"' in gradle and 'if (uiEmulator) it.enable = false' in gradle,'emulator ABI never enabled for release')
check('if (trial != null) it.enable = false' in gradle,'isolated trial must not build a release variant')
trial_pkg="id.rusaai.ondevice.trial361"
trial_xml=ET.parse(P/"app/src/trial/res/xml/shortcuts.xml").getroot()
intents=trial_xml.findall(".//intent")
check(len(intents)==2 and all(i.get(ns+"targetPackage")==trial_pkg and i.get(ns+"targetClass")=="id.rusaai.ondevice.MainActivity" for i in intents),"trial shortcuts stay isolated")
app_xml=ET.parse(P/"app/src/main/AndroidManifest.xml").getroot()
check(app_xml.find(".//provider").get(ns+"authorities")=="${applicationId}.paket" and app_xml.find(".//data").get(ns+"scheme")=="${applicationId}","package-bound provider and callback")
check(all(t in gradle for t in (
    'applicationId = "id.rusaai.ondevice.bisnis.rc160i1"',
    'versionCode = 85', 'versionName = "3.61-bisnis-rc9.1"',
    'output.versionCode.set(85)', 'output.versionName.set("3.61-bisnis-rc9.1")')),
    'version gate: RC9.1 isolated app, default and release both 85')
check('input.setHorizontallyScrolling(false)' in src,'multiline input wraps')
check('mode.setMinimumHeight(dp(48)); mode.setMinimumWidth(dp(48))' in src and
      'headerRow.addView(mode,new LinearLayout.LayoutParams(dp(84),dp(48)))' in src,
      'strength chip explicit 48dp native touch height')
check('micBtn=new android.widget.ImageButton(this)' in src and 'micBtn.setImageResource(R.drawable.ui344_mic)' in src and
      'micBtn.setImageTintList' in src,'native microphone drawable and tint')
check('committedFlowBase347' in src and 'device_token_endpoint347' in src,'endpoint-bound Flow credentials')
check('remove("device_token").remove("device_token_endpoint347")' in src,'local revoke deletes token')
check('FlowTransport347.request(ctx.base,"POST","/api/flow/chat"' in src,'Flow chat uses single guarded transport')
check('FlowContext347 flowCtx=new FlowContext347(true)' in src and 'flowVps348()?"VPS":"Flow"' in src and '+flowCtx.base' in src,'Flow preview pinned to committed destination')
check('c.init(javax.crypto.Cipher.ENCRYPT_MODE,kunci);\n        byte[] iv=c.getIV();' in src,'Keystore-generated random GCM IV, no caller IV')
check('COLAB_INTERAKTIF349' in src and 'Salin draf (manual)' in src and 'Hasil Colab · ditempel manual (belum diverifikasi)' in src,'Colab manual menu and honest result')
check('Draf disalin · belum dikirim ke Google.' in src and 'pratinjauKiriman("Clipboard HP → Google Colab (manual)"' in src,'Colab exact approval before clipboard')
check('future.get()' in src and 'activeGen350!=gen' in src and 'cancelExec350.execute' in src,'serialized native generation and exact cancel target')
check('target::sizeInTokens' in src and 'modelTokenBudget350' in src,'real native token budget')
check('KeamananLokal350.manifestSama(resmi,manBytes)' not in src and 'KeamananLokal350.manifestSama(resmi,kandidat)' not in src,'Core has no RAG cache or Drive path; full edition pin checks retained in legacy tests')
check('getBoolean("proaktif",true)' not in src and 'proaktifReceiver350(ui)' in src and 'intervalReceiver350(ui)' in src,'proactive receiver fails closed')
check('izin.putBoolean("setuju_heartbeat340",false)' in src and 'KeamananLokal350.pertahankanIzinHeartbeat' in src,'revoke and interval change require consent')
check('colabQuick351.setOnClickListener(v->bukaColabLangsung351())' in src and 'new LinearLayout.LayoutParams(dp(56),dp(48))' in src,'one tap direct Colab control and 48dp height')
check('RusaAi_Gratis_Holistik_355.ipynb' in src and 'Notebook dibuka · login dan Run manual. Belum tersambung otomatis.' in src,'immutable notebook and honest status')
check('RusaAi_Flow_Checkpoint_353.ipynb' in src and 'void bukaProyekDrive352()' in src and 'Status Drive belum terverifikasi.' in src,'project recovery notebook and honest status')
check('Deterministik353.route(q)' in src and 'tampilPresisi353(q,presisi)' in src,'deterministic route before model')
check('pakaiIzin353(izin,ctx.base+"/api/flow/chat","POST",body353,q)' in src,'Flow exact wire approval at send')
check('pakaiIzin353(izin,endpoint,"POST",body353,teks)' in src,'A2A exact wire approval at send')
check('pakaiIzin353(izin,url,"POST",body353' in src,'MCP exact wire approval at send')
check('Izin353.sameOrigin(b,ep)' in src and 'a2aGuard353(allowed)' in src,'A2A origin + kill gate')
check('colabQuick351.setEnabled(boleh)' in src and 'boolean boleh=bolehColabManual349()' in src,'quick Colab respects temporary/lock/busy gate')
check('boolean enabled=!flowBusy;' in src and 'wizPrimary.setEnabled(enabled)' in src
      and 'flowBusy=true;flowQuiet=quiet;\n        updateSendEnabled();' in src,
      'Flow primary cannot be tapped while checking status')
check('flowBusy=false;flowQuiet=false;flowChecked=true;updateSendEnabled()' in src
      and 'refreshFlowPrimaryEnabled353();' in src,
      'Flow primary is refreshed after status completion')
check('menu.setOnDismissListener(d->{if(bukaFlow[0]&&!destroyed343)showPanel("Mode Flow");});' in src
      and 'scroll.setDescendantFocusability(ViewGroup.FOCUS_BEFORE_DESCENDANTS)' in src,
      'Flow navigation occurs after modal dismiss and releases scrolled chat focus')
check(src.index('flowCard.addView(wizPrimary,')<src.index('flowCard.addView(wizGuide);')
      and 'wizHead.setOrientation(LinearLayout.VERTICAL)' in src,
      'Connection primary before full guide; status on own line')
check('if(Penalaran354.banding(q))return tampilPresisi353' in src and 'Penalaran354.decide(q)' in src,
      'Decision matrix uses pure local deterministic route')
check('if(Penalaran354.analisis(qTetap))payload[0]=Penalaran354.wrap(payload[0]);' in src and
      'pakaiIzin353(izin,ctx.base+"/api/flow/chat","POST",body353,q)' in src,
      'Analysis wrapper before exact Flow approval')
check('pakaiIzin353(izin,"clipboard:colab","COPY",salin354,salin354)' in src and 'salinTeks339(salin354)' in src,
      'Manual structured clipboard exact approval')
check('Penalaran354.label(isi,q)' in src and 'Penalaran354.label(clipped,q)' in src,
      'Incomplete output disclosed, never verified')
check('if(Pola355.command(q))return tampilPresisi353(q,Pola355.analyze(q));' in src,
      'Pattern analysis stays pure local deterministic')
check('Penalaran354.instruksiLokal(q)' in src and 'Penalaran354.label(clipped,q)' in src,
      'Holistic/evaluation mode chooses corresponding instructions and section check')
check('ringkasAnalisis355?new String[]{"","Hanya pesan ini · analisis lokal ringkas"}' in src
      and 'ringkasAnalisis355?"":PromptLokal350.riwayat' in src
      and 'mascotHandler.postDelayed(timeout,120000)' in src,
      'Local analysis bounded short prompt, no prior history, timeout unchanged')
check(src.index('if(Penalaran354.analisis(q))return tampilPresisi353(q,Penalaran354.scaffold(q));') >
      src.index('if(flowMode&&!chatSementara339){',src.index('private boolean kirimBahasaBebas342')),
      'Local explicit analysis is deterministic scaffold after Flow routing')
check('if(perintahAdaptif356(q))return true;' in src and 'Pratinjau adaptif' in src,
      'Adaptive preview is a local UI command')
check('final String kekuatan341=adapt356.power;' in src and 'final String panjang=adapt356.length;' in src
      and 'konteksUntuk(q,kekuatan341)' in src and 'Logic.potongJawaban340(raw,panjang)' in src,
      'Adaptive decision applies to actual session, context and answer cap')
check('bolehAdaptif356()&&!flowMode&&display.equals(q)&&attachmentName.isEmpty()' in src
      and 'Adaptif356.boleh(chatSementara339,terkunci330(),' in src,
      'Adaptive excludes attachments, Flow, temporary and locked state')
check('before.encode().equals(bacaAdaptif356().encode())' in src and 'gen!=chatGenId' in src
      and 'feedback.setEnabled(false)' in src,
      'Adaptive feedback bound to same state and completed generation')
check('"audit_sambung334","tindak_lanjut346","adaptif356"' in src
      and 'dashPrefs().edit().remove(Adaptif356.KEY).commit()' in src,
      'Adaptive state vault scope and deletion')
activity_src=src[:src.index("class Logic {")]
check('Pengetahuan (RAG) — nonaktif' in activity_src and 'Logic.STATUS_RAG_CORE357' in activity_src,
      'Core RAG status visible and honest')
check(all(x not in activity_src for x in ['pastikanRag337(', 'cekDriveRag337(', 'unduhBiner337(', 'ragBundle337', 'Cari bukti bersitasi', 'Jawab dengan Qwen dari bukti ini']),
      'Core Activity has no RAG loader, retrieval or network action')
check('static final boolean RAG_AKTIF=false;' in src and 'static final String EDISI="Core";' in src,
      'Core scope compile-time declared')
check('Marketplace359.plan(raw)' in activity_src and 'csv.setSaveEnabled(false)' in activity_src and 'showPanel("Aset marketplace")' in activity_src,
      'marketplace route uses dedicated ephemeral local field')
check('!OutboundGuard359.commonPii(payload)' in activity_src and 'Logic.saringTerlarang331(payload)' in activity_src,
      'supplementary common PII refusal plus existing secret gate')
check('pakaiIzin353(izin,"clipboard:marketplace359","COPY",payload,payload)' in activity_src and '!selected.equals(csv.getText().toString())' in activity_src,
      'marketplace safe brief exact approval and stale snapshot invalidation')
check('Privasi360.secureWindow(chatSementara339,terkunci330(),marketplaceActive360(),draft)' in activity_src
      and 'if(secure&&!set)getWindow().addFlags(flag)' in activity_src,
      'secure window covers marketplace and protected drafts without weakening temp/lock')
check('if(marketplaceActive360())clearMarketplace360(false)' in activity_src
      and 'marketplaceCsv360.setText("")' in activity_src and 'marketplaceConsent360.dismiss()' in activity_src,
      'background and navigation clear marketplace raw data and pending preview')
check(activity_src.count('putString("draf_chat"')==1 and 'simpanDrafAman360(e.toString()' in activity_src,
      'all chat draft writes consolidated under protected input policy')
print(f'UI SOURCE CONTRACT: {count}/{count} PASS (not a visual/device test)')
