const $ = id => document.getElementById(id);
let model = JSON.parse($('model-data').textContent);
const metrics = {made:'Выпуск', sold:'Продажи', stock:'Остаток', lost:'Дефицит', batches:'Партии'};
const periods = {week:'Каждую неделю',total:'За весь период',last:'В конце периода'};
const signs = {'<=':'≤','=':'=','>=':'≥'};
const item = () => ({name:'',initial:0,batch:'1',limit:'0',demand:'0',contract:'0',cost:0,price:0,holding:0,penalty:0,fine:0,weights:[1,0,0,0,0]});
const groups = ['resources','materials','rules'];
function element(tag, text) {
    const node=document.createElement(tag);
    if (text!==undefined) node.textContent=text;
    return node;
}
function field(obj,key,type='number',options=null) {
    const el=element(options?'select':'input');
    if(options) {
        for(const [value,label] of Object.entries(options)) el.add(new Option(label,value));
    } else {
        el.type=['text','name'].includes(type)?'text':'number';
        if(el.type==='number') {
            el.step=type==='int'?'1':'any';
            if(type!=='signed') el.min=0;
        }
        if(type==='name') el.maxLength=120;
    }
    el.required=true;
    el.value=obj[key];
    el.oninput=()=>{
        obj[key]=el.type==='number'?el.valueAsNumber:el.value;
        if(type==='name') {
            document.querySelectorAll('[data-product]').forEach(n=>n.textContent=model.items[n.dataset.product].name);
        }
        summary();
    };
    return el;
}
function productName(i) {
    const label=element('span',model.items[i].name);
    label.dataset.product=i;
    return label;
}
function table(id,headers,rows) {
    const box=$(id).querySelector('.scroll');
    box.replaceChildren();
    if(!rows.length) { box.append(element('small','Нет строк')); return; }
    const t=element('table');
    const head=t.createTHead().insertRow();
    for(const title of headers) {
        const th=element('th');th.append(title);head.append(th);
    }
    const body=t.createTBody();
    rows.forEach((values,i)=>{
        const row=body.insertRow();
        values.forEach((node,j)=>{
            if(node.matches('input,select')) node.setAttribute('aria-label',head.cells[j].textContent+' · строка '+(i+1));
            row.insertCell().append(node);
        });
    });
    box.append(t);
}
function removeButton(group,i) {
    const b=element('button','Удалить');
    b.type='button';b.className='ghost';
    b.disabled=group==='items'&&model.items.length===1;
    b.onclick=()=>{
        if(!confirm('Удалить строку «'+model[group][i].name+'» из модели?')) return;
        model[group].splice(i,1);
        if(group==='items') for(const g of groups) model[g].forEach(r=>r.rates.splice(i,1));
        render();
    };
    return b;
}
function objective() {
    const custom=['min','max'].includes(model.goal);
    const profit=model.goal==='profit';
    $('explain').textContent=custom?'Введите коэффициенты со знаком за единицу каждого показателя. Ноль исключает слагаемое. Суммируем по всем изделиям и неделям.':
        'Ставки за единицу в рублях. Хранение оплачивается за неделю.'+(profit?' Цена — чистая выручка от продажи. Потери здесь — дополнительный штраф сверх недополученной выручки.':' Потери — стоимость одной упущенной продажи.');
    const columns=profit?['cost','price','holding','fine']:['cost','holding','penalty'];
    const names={cost:'Выпуск',price:'Цена',holding:'Хранение',fine:'Доп. штраф',penalty:'Потери'};
    table('objective',['Изделие',...(custom?Object.values(metrics):columns.map(k=>names[k]))],
        model.items.map((p,i)=>[productName(i),...(custom?p.weights.map((v,j)=>field(p.weights,j,'signed')):columns.map(k=>field(p,k)))]));
    summary();
}
function summary() {
    $('count').textContent=model.items.length+' изд. · '+model.weeks+' нед. · Ветви и границы';
    const box=$('formula');
    box.replaceChildren(element('b',(['cost','min'].includes(model.goal)?'Минимум':'Максимум')+' суммы за весь период'));
    for(const p of model.items) {
        const w=model.goal==='cost'?[p.cost,0,p.holding,p.penalty,0]:
            model.goal==='profit'?[-p.cost,p.price,-p.holding,-p.fine,0]:p.weights;
        const terms=w.map((v,i)=>v?(v<0?' − ':' + ')+Math.abs(v)+' × '+Object.values(metrics)[i].toLowerCase():'').join('').replace(/^ \+ /,'');
        box.append(element('div',(p.name||'Новое изделие')+' · '+(terms||'0')));
    }
}
function render() {
    $('model-name').value=model.name;$('weeks').value=model.weeks;$('goal').value=model.goal;
    table('items',['Название','На старте','Партия','Склад','Спрос','Договор',''],
        model.items.map((p,i)=>[field(p,'name','name'),field(p,'initial','int'),
            ...['batch','limit','demand','contract'].map(k=>field(p,k,'text')),removeButton('items',i)]));
    objective();
    for(const g of groups) {
        const labels=g==='rules'?['Показатель','Период','Знак','Граница']:g==='materials'?['На старте','Резерв','Приход']:['Фонд'];
        table(g,['Название',...labels,...model.items.map((p,i)=>productName(i)),''],
            model[g].map((r,i)=>{
                const extra=g==='rules'?[field(r,'metric','',metrics),field(r,'period','',periods),field(r,'sign','',signs)]:
                    g==='materials'?[field(r,'initial'),field(r,'reserve')]:[];
                return [field(r,'name','name'),...extra,field(r,'values','text'),
                    ...r.rates.map((v,j)=>field(r.rates,j,g==='rules'?'signed':'number')),removeButton(g,i)];
            }));
    }
}
document.querySelectorAll('[data-add]').forEach(button=>button.onclick=()=>{
    const g=button.dataset.add;
    if(g==='items') {
        model.items.push(item());
        for(const key of groups) model[key].forEach(r=>r.rates.push(0));
    } else {
        const extra=g==='materials'?{initial:0,reserve:0}:g==='rules'?{metric:'made',sign:'<=',period:'week'}:{};
        model[g].push({name:'',values:'0',rates:model.items.map(()=>0),...extra});
    }
    render();
    $(g).querySelector('tbody tr:last-child input').focus();
});
$('weeks').oninput=()=>{model.weeks=$('weeks').valueAsNumber;summary()};
$('model-name').oninput=()=>model.name=$('model-name').value;
$('goal').onchange=()=>{model.goal=$('goal').value;objective()};
$('blank').onclick=()=>{
    if(!confirm('Очистить текущую форму? Сохранённые расчёты останутся в истории.')) return;
    model={name:'Новая модель',weeks:1,goal:'cost',items:[item()],resources:[],materials:[],rules:[]};
    render();
};
$('save').onclick=()=>{
    const link=element('a');
    link.href=URL.createObjectURL(new Blob([JSON.stringify(model,null,2)],{type:'application/json'}));
    link.download='model.json';link.click();URL.revokeObjectURL(link.href);
};
$('load').onclick=()=>$('file').click();
$('file').onchange=async()=>{
    const f=$('file').files[0];if(!f)return;
    const previous=model;
    try {
        if(f.size>2000000)throw Error();
        const data=JSON.parse(await f.text());
        const next=data.inputs?.model??data;
        if(!Array.isArray(next.items)||!next.items.length||next.items.length>250||
            !groups.every(g=>Array.isArray(next[g])&&next[g].length<=250&&next[g].every(r=>Array.isArray(r.rates)&&r.rates.length===next.items.length))||
            !next.items.every(p=>Array.isArray(p.weights)&&p.weights.length===5)) throw Error();
        model=next;render();$('error').textContent='';
    } catch {model=previous;render();$('error').textContent='Выберите JSON конструктора модели.'}
    $('file').value='';
};
$('studio').onsubmit=async event=>{
    event.preventDefault();
    $('submit').disabled=true;$('error').textContent='Идёт оптимизация…';
    try {
        const response=await fetch(location.pathname,{method:'POST',headers:{'Content-Type':'application/json',
            'X-CSRFToken':$('studio').elements.csrfmiddlewaretoken.value},body:JSON.stringify(model)});
        const data=await response.json();
        if(data.url) location.assign(data.url);
        else $('error').textContent=data.error;
    } catch { $('error').textContent='Не удалось получить результат. Проверьте вход и соединение.'; }
    finally { $('submit').disabled=false; }
};
render();
