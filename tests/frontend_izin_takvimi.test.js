const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(
    path.join(__dirname, '..', 'frontend', 'js', 'core.js'),
    'utf8'
);
const checkbox = { checked: false };
const elements = {
    takvim_ozurlu_goster: checkbox,
    tree_detay_govde: { innerHTML: '' },
    lbl_onizleme_toplam: { innerText: '' }
};
const context = vm.createContext({
    document: { getElementById: id => elements[id] || null }
});

function sourceBetween(startMarker, endMarker) {
    const start = source.indexOf(startMarker);
    const end = source.indexOf(endMarker, start);
    assert(start >= 0 && end > start, `Could not find source between ${startMarker} and ${endMarker}`);
    return source.slice(start, end);
}

vm.runInContext(sourceBetween(
    '        const OZURSUZ_TURLER = new Set',
    '        function takvimiCiz()'
), context);

const turI = String.fromCharCode(304);
const excusedRecords = [turI, 'I', 'S', 'SV', 'R'].map(tur => ({ tur }));

assert.equal(vm.runInContext("dilekceyeAlinabilir({tur:'D'})", context), true);
assert.equal(vm.runInContext("dilekceyeAlinabilir({tur:'SV'})", context), false);
assert(excusedRecords.every(record =>
    !vm.runInContext(`takvimdeGosterilebilir(${JSON.stringify(record)})`, context)
), 'Excused attendance is hidden by default');
assert.equal(vm.runInContext("takvimdeGosterilebilir({tur:'G'})", context), false);

checkbox.checked = true;
assert(excusedRecords.every(record =>
    vm.runInContext(`takvimdeGosterilebilir(${JSON.stringify(record)})`, context)
), 'Excused attendance appears when enabled');
assert.equal(vm.runInContext("takvimdeGosterilebilir({tur:'N'})", context), false);

const colors = [turI, 'S', 'SV', 'R'].map(tur =>
    vm.runInContext(`takvimKayitRengi(${JSON.stringify({ tur })})`, context).bg
);
assert.equal(new Set(colors).size, colors.length, 'Excused categories have distinct colors');

context.seciliDevamsizliklar = [
    { id: 's1', tarih: '01/01/2026', tur: 'S', secili: false },
    { id: 'd1', tarih: '02/01/2026', tur: 'D', gun: '1', secili: false }
];
context.geciciDevamsizliklar = [];
context.seciliOgrenci = {};
context.calMonth = 0;
context.calYear = 2026;
context.aktifTakvimiCiz = () => {};
context.onizlemeGuncelle = () => {};

vm.runInContext(sourceBetween(
    '        function hucreTikla(',
    '        function hucreSagTikla('
), context);
vm.runInContext("hucreTikla('01/01/2026')", context);
assert.equal(context.geciciDevamsizliklar.length, 0, 'Clicking an excused-only date does not select it');

vm.runInContext(sourceBetween(
    '        function topluSecim(',
    '        let ozelBas = null'
), context);
vm.runInContext("topluSecim('tumu')", context);
assert.equal(context.seciliDevamsizliklar.find(record => record.id === 'd1').secili, true);
assert.equal(context.seciliDevamsizliklar.find(record => record.id === 's1').secili, false);

context.seciliDevamsizliklar.forEach(record => { record.secili = true; });
vm.runInContext(sourceBetween(
    '        let seciliOnizlemeSatirlari = [];',
    '        function onizlemeCikar()'
), context);
vm.runInContext('onizlemeGuncelle()', context);
assert(elements.tree_detay_govde.innerHTML.includes('d1'));
assert(!elements.tree_detay_govde.innerHTML.includes('s1'), 'Excused attendance is excluded from preview');

const pdfRecords = [];
context.gercekPdfIstegiAt = records => pdfRecords.push(...records);
context.bildirimGoster = () => {};
vm.runInContext(sourceBetween(
    '        function pdfCiktisiAl()',
    '        function gercekPdfIstegiAt('
), context);
vm.runInContext('pdfCiktisiAl()', context);
assert.deepEqual(pdfRecords.map(record => record.tur), ['D'], 'Excused attendance is excluded from petition PDF data');

console.log('Izin takvimi self-test passed');
