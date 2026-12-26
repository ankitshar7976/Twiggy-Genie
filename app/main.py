import os,json,asyncio
from fastapi import FastAPI,Header,HTTPException,Request
from fastapi.responses import HTMLResponse,StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from . import core
from mcp.server.fastmcp import FastMCP
TOKEN=os.getenv('GENIE_API_TOKEN','local-demo-token')
ENABLE_MCP=os.getenv('ENABLE_MCP','true').lower() in {'1','true','yes'}
app=FastAPI(title='Twiggy Genie Commerce API',version='1.0.0')
def check(token):
 if token!=f'Bearer {TOKEN}':raise HTTPException(401,'Bearer token required')
def fail(fn,*args,**kw):
 try:return fn(*args,**kw)
 except ValueError as e:raise HTTPException(400,str(e))
class Query(BaseModel):
 city:str|None=None;diet:str|None=None;exclude_allergens:list[str]=Field(default_factory=list);max_price:int|None=None;min_spice:int|None=None;max_eta:int|None=None;limit:int=20
class Item(BaseModel):
 dish_id:str;quantity:int=1
class Confirm(BaseModel):
 confirm:bool=False
class Chat(BaseModel):
 message:str;profile:dict=Field(default_factory=dict)
@app.get('/health')
def health():return {'ok':True,'restaurants':len(core.RESTAURANTS),'dishes':len(core.DISHES)}
@app.get('/restaurants')
def restaurants(city:str|None=None,authorization:str|None=Header(None)):
 check(authorization);return [r for r in core.RESTAURANTS if not city or r['city'].lower()==city.lower()]
@app.get('/restaurants/{restaurant_id}/menu')
def menu(restaurant_id:str,authorization:str|None=Header(None)):
 check(authorization);return fail(core.menu,restaurant_id)
@app.post('/search')
def search(q:Query,authorization:str|None=Header(None)):
 check(authorization);return core.search(**q.model_dump())
@app.get('/cart')
def cart(x_user_id:str=Header(...),authorization:str|None=Header(None)):
 check(authorization);return fail(core.cart,x_user_id)
@app.post('/cart/items')
def add(item:Item,x_user_id:str=Header(...),authorization:str|None=Header(None)):
 check(authorization);return fail(core.add,x_user_id,item.dish_id,item.quantity)
@app.delete('/cart/items/{dish_id}')
def remove_one(dish_id:str,x_user_id:str=Header(...),authorization:str|None=Header(None)):
 check(authorization);return fail(core.remove_one,x_user_id,dish_id)
@app.delete('/cart')
def clear(x_user_id:str=Header(...),authorization:str|None=Header(None)):
 check(authorization);return fail(core.clear,x_user_id)
@app.post('/orders')
def checkout(body:Confirm,x_user_id:str=Header(...),authorization:str|None=Header(None)):
 check(authorization);return fail(core.checkout,x_user_id,body.confirm)
@app.get('/orders')
def order_history(x_user_id:str=Header(...),authorization:str|None=Header(None)):
 check(authorization);return fail(core.order_history,x_user_id)
@app.get('/orders/{order_id}')
def order(order_id:int,x_user_id:str=Header(...),authorization:str|None=Header(None)):
 check(authorization);return fail(core.order,x_user_id,order_id)
@app.post('/chat/stream')
async def chat(req:Chat,x_user_id:str=Header(...),authorization:str|None=Header(None)):
 check(authorization);fail(core.auth,x_user_id)
 async def events():
  def ev(kind,data):return f'event: {kind}\ndata: {json.dumps(data)}\n\n'
  parsed=core.parse_intent(req.message,req.profile)
  yield ev('tool_call',{'name':'search_dishes','arguments':parsed})
  await asyncio.sleep(0.03)
  results=core.search(**parsed)
  yield ev('tool_result',{'count':len(results),'items':results[:5]})
  if parsed['max_eta'] is not None:
   message='Delivery time cannot be guaranteed without a delivery address and travel-time estimate. Here are no matches until ETA can be verified; remove the time constraint to browse.'
  elif not parsed['city']:
   message='Please specify your city (Bengaluru, Mumbai, Delhi, Hyderabad, Chennai or Pune) before ordering.'
  elif not results:message='No dishes match all your filters. Try changing your budget or preferences.'
  else:message=f'Found {len(results)} matching dishes in {parsed["city"]}. Choose a dish to add to cart. I will ask for confirmation before placing any order.'
  yield ev('message',{'text':message});yield ev('done',{})
 return StreamingResponse(events(),media_type='text/event-stream',headers={'Cache-Control':'no-cache','X-Accel-Buffering':'no'})
@app.get('/',response_class=HTMLResponse)
def homepage():
 html=(core.ROOT/'app/index.html').read_text(encoding='utf-8')
 token=json.dumps(TOKEN).replace('<','\\u003c')
 return html.replace('__GENIE_API_TOKEN__',token)
# Real MCP protocol endpoint, same commerce functions and user-scoped operations.
mcp=FastMCP('Twiggy Genie',stateless_http=True,json_response=True,streamable_http_path='/')
@mcp.tool()
def search_dishes(city:str='',diet:str='',exclude_allergens:list[str]|None=None,max_price:int|None=None,min_spice:int|None=None,max_eta:int|None=None,limit:int=20):
 """Search menu with dietary/allergen/budget filters. ETA cannot be promised without a destination."""
 return core.search(city or None,diet or None,exclude_allergens,max_price,min_spice,max_eta,limit)
@mcp.tool()
def get_menu(restaurant_id:str):return core.menu(restaurant_id)
@mcp.tool()
def get_cart(user_id:str):return core.cart(user_id)
@mcp.tool()
def add_to_cart(user_id:str,dish_id:str,quantity:int=1):return core.add(user_id,dish_id,quantity)
@mcp.tool()
def place_order(user_id:str,confirm:bool=False):return core.checkout(user_id,confirm)
@mcp.tool()
def get_order_status(user_id:str,order_id:int):return core.order(user_id,order_id)
# NOTE: MCP authentication must be enforced at gateway/proxy for production.
if ENABLE_MCP:app.mount('/mcp',mcp.streamable_http_app())
mcp_lifespan=None
@app.on_event('startup')
async def startup():
 global mcp_lifespan
 if not ENABLE_MCP:return
 session_manager=mcp.session_manager
 if hasattr(session_manager,'run'):
  mcp_lifespan=session_manager.run()
  await mcp_lifespan.__aenter__()
 else:
  await session_manager.__aenter__()
@app.on_event('shutdown')
async def shutdown():
 global mcp_lifespan
 if not ENABLE_MCP:return
 if mcp_lifespan is not None:
  await mcp_lifespan.__aexit__(None,None,None)
 else:
  await mcp.session_manager.__aexit__(None,None,None)
