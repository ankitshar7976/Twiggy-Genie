import json, os, re, sqlite3, math, threading
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RESTAURANTS=json.loads((ROOT/'data/restaurants.json').read_text(encoding='utf-8'))
DISHES=json.loads((ROOT/'data/dishes.json').read_text(encoding='utf-8'))
R={x['id']:x for x in RESTAURANTS}; D={x['id']:x for x in DISHES}
DB=os.getenv('DB_PATH',str(ROOT/'genie.db'))
lock=threading.RLock()
def conn():
 c=sqlite3.connect(DB,check_same_thread=False);c.row_factory=sqlite3.Row
 c.execute('CREATE TABLE IF NOT EXISTS cart (user TEXT,dish TEXT,qty INTEGER,PRIMARY KEY(user,dish))')
 c.execute('CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY AUTOINCREMENT,user TEXT,items TEXT,total INTEGER,status TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP)')
 c.commit();return c
def auth(user):
 if not user or not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}',user):raise ValueError('Invalid user')
 return user
def search(city=None,diet=None,exclude_allergens=None,max_price=None,min_spice=None,max_eta=None,limit=20):
 exclude={str(a).lower().rstrip('s') for a in (exclude_allergens or [])}
 out=[]
 for d in DISHES:
  r=R[d['restaurant_id']]
  if not r['is_open'] or (city and r['city'].lower()!=city.lower()):continue
  if diet=='veg' and d['veg_type']!='veg':continue
  if diet=='jain' and (d['veg_type']!='veg' or not d['jain_friendly']):continue
  if diet=='nonveg' and d['veg_type']!='nonveg':continue
  if exclude and any(str(a).lower().rstrip('s') in exclude for a in d['allergens']):continue
  if max_price is not None and d['price']>max_price:continue
  if min_spice is not None and d['spice_level']<min_spice:continue
  # Without an address, travel ETA is unknown. Do not claim 30-min delivery.
  if max_eta is not None:continue
  out.append({**d,'restaurant_name':r['name'],'city':r['city'],'restaurant_open':True,'eta_minutes':None})
 return sorted(out,key=lambda x:(-x['rating'],x['price']))[:max(1,min(limit,100))]
def menu(restaurant_id):
 if restaurant_id not in R:raise ValueError('Unknown restaurant')
 return {'restaurant':R[restaurant_id],'dishes':[d for d in DISHES if d['restaurant_id']==restaurant_id]}
def cart(user):
 user=auth(user)
 with lock:
  c=conn();rows=c.execute('SELECT dish,qty FROM cart WHERE user=?',(user,)).fetchall();c.close()
 items=[{'dish':D[row['dish']],'quantity':row['qty'],'line_total':D[row['dish']]['price']*row['qty']} for row in rows]
 return {'items':items,'total':sum(x['line_total'] for x in items)}
def add(user,dish,qty=1):
 auth(user)
 if dish not in D:raise ValueError('Unknown dish')
 if not R[D[dish]['restaurant_id']]['is_open']:raise ValueError('Restaurant closed')
 if not isinstance(qty,int) or qty<1 or qty>20:raise ValueError('Quantity must be 1-20')
 with lock:
  c=conn();c.execute('INSERT INTO cart VALUES(?,?,?) ON CONFLICT(user,dish) DO UPDATE SET qty=min(20,qty+excluded.qty)',(user,dish,qty));c.commit();c.close()
 return cart(user)
def remove_one(user,dish):
 auth(user)
 if dish not in D:raise ValueError('Unknown dish')
 with lock:
  c=conn()
  row=c.execute('SELECT qty FROM cart WHERE user=? AND dish=?',(user,dish)).fetchone()
  if row is None:
   c.close();raise ValueError('Dish is not in cart')
  if row['qty']<=1:c.execute('DELETE FROM cart WHERE user=? AND dish=?',(user,dish))
  else:c.execute('UPDATE cart SET qty=qty-1 WHERE user=? AND dish=?',(user,dish))
  c.commit();c.close()
 return cart(user)
def clear(user):
 with lock:
  c=conn();c.execute('DELETE FROM cart WHERE user=?',(auth(user),));c.commit();c.close()
 return cart(user)
def checkout(user,confirm=False):
 if confirm is not True:raise ValueError('Explicit confirmation required before ordering')
 with lock:
  result=cart(user)
  if not result['items']:raise ValueError('Cart empty')
  restaurants={x['dish']['restaurant_id'] for x in result['items']}
  if len(restaurants)!=1:raise ValueError('One restaurant per order; remove other items')
  if not all(R[r]['is_open'] for r in restaurants):raise ValueError('Restaurant closed')
  c=conn();cur=c.execute('INSERT INTO orders(user,items,total,status) VALUES(?,?,?,?)',(auth(user),json.dumps(result['items']),result['total'],'placed'));c.execute('DELETE FROM cart WHERE user=?',(user,));c.commit();oid=cur.lastrowid;c.close()
 return {'order_id':oid,'status':'placed','total':result['total'],'simulated':True}
def order(user,order_id):
 c=conn();row=c.execute('SELECT * FROM orders WHERE user=? AND id=?',(auth(user),order_id)).fetchone();c.close()
 if not row:raise ValueError('Order not found')
 # deterministic status simulation, no real courier or delivery
 return {'order_id':row['id'],'status':row['status'],'total':row['total'],'created':row['created'],'items':json.loads(row['items']),'simulated':True}
def order_history(user):
 user=auth(user)
 with lock:
  c=conn();rows=c.execute('SELECT id,items,total,status,created FROM orders WHERE user=? ORDER BY id DESC LIMIT 50',(user,)).fetchall();c.close()
 return [{'order_id':row['id'],'status':row['status'],'total':row['total'],'created':row['created'],'item_count':sum(item['quantity'] for item in json.loads(row['items'])),'simulated':True} for row in rows]
def parse_intent(text,profile=None):
 profile=profile or {};s=text.lower()
 city=profile.get('city') or next((c for c in ['Bengaluru','Mumbai','Delhi','Hyderabad','Chennai','Pune'] if c.lower() in s),None)
 diet=profile.get('diet')
 if re.search(r'\b(jain)\b',s):diet='jain'
 elif re.search(r'\b(non[- ]?veg|nonvegetarian)\b',s):diet='nonveg'
 elif re.search(r'\b(vegetarian|veg|i am veg)\b',s):diet='veg'
 allergens=list(profile.get('allergens') or [])
 for match in re.finditer(r'\b(?:no|without|allergic to|avoid)\s+(peanuts?|nuts?|milk|dairy|egg|soy|wheat|gluten|sesame)\b',s):allergens.append(match.group(1).rstrip('s'))
 money=re.search(r'(?:under|below|less than|within|upto|up to)\s*(?:₹|rs\.?\s*)?(\d+)',s)
 eta=re.search(r'(?:in|within|under)\s*(\d+)\s*(?:minutes?|mins?)',s)
 return {'city':city,'diet':diet,'exclude_allergens':sorted(set(allergens)),'max_price':int(money.group(1)) if money else None,'min_spice':4 if re.search(r'\b(spicy|hot)\b',s) else None,'max_eta':int(eta.group(1)) if eta else None}
