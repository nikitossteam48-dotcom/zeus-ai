'use strict';
const byId = id => document.getElementById(id);
const groups = {
  batch: [['qty','Количество, шт.',10,1,1],['stock','Материал, ₽/шт.',100]],
  cut: [['length','Длина реза, м',2],['meter','Рез, ₽/м',40],['holes','Врезки, шт.',3,0,1],
        ['pierce','Цена врезки, ₽',5],['setup','Наладка партии, ₽',250]],
  coat: [['width','Ширина, мм',500],['height','Высота, мм',400],['faces','Стороны, 1 или 2',2,1,1,2],
         ['area','Точная площадь, м² (0 = авто)',0],['rate','Цена слоя, ₽/м²',300],
         ['layers','Слоёв, шт.',1,1,1],['prep','Подготовка партии, ₽',200]],
  terms: [['markup','Наценка, %',20],['minimum','Минимум за заказ, ₽',0]]
};
const labels = ['Рез, м','Площадь, м²','Резка, ₽','Покраска, ₽','Материал, ₽','База, ₽','Итого, ₽','За штуку, ₽'];
for (const [group, fields] of Object.entries(groups)) {
  for (const [id,label,value,min=0,step='any',max=1e9] of fields) {
    const el = document.createElement('label');
    el.textContent = label;
    const input = document.createElement('input');
    Object.assign(input,{type:'number',id,defaultValue:String(value),min,step,max,required:true});
    el.append(input);
    byId(group).append(el);
  }
}
let csv;
function update() {
  const v = {laser:byId('laser').checked,powder:byId('powder').checked};
  for (const [group,fields] of Object.entries(groups)) {
    for (const [id] of fields) {
      const field = byId(id);
      field.disabled = (group==='cut' && !v.laser) || (group==='coat' && !v.powder);
      v[id] = field.disabled ? 0 : field.valueAsNumber;
    }
  }
  const invalid = !byId('quote').checkValidity() || !(v.powder || v.laser)
    || (v.powder && !v.area && !(v.width && v.height));
  byId('save').disabled = invalid;
  if (invalid) {
    byId('total').textContent = '—';
    byId('details').textContent = 'Включи услугу, проверь поля и площадь.';
    return;
  }
  const result = estimate(v);
  const fmt = n => n.toLocaleString('ru-RU',{maximumFractionDigits:4});
  byId('total').textContent = result.total.toLocaleString('ru-RU',{style:'currency',currency:'RUB'});
  byId('details').textContent = Object.values(result).map((n,i)=>labels[i]+' · '+fmt(n)).join('  /  ');
  const lines = Object.values(groups).flat().filter(([id])=>!byId(id).disabled)
    .map(([id,label])=>label+';'+v[id]);
  csv = ['Показатель;Значение',...lines,...Object.values(result).map((n,i)=>labels[i]+';'+n.toFixed(4))].join('\r\n');
}
byId('quote').oninput = update;
byId('quote').onsubmit = e => e.preventDefault();
byId('reset').onclick = () => {byId('quote').reset();update();};
byId('save').onclick = () => {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'}));
  a.download = 'zeus.csv';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
update();
