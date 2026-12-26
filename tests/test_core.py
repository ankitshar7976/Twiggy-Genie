from app import core
from app import main
import pytest
def test_dataset():assert len(core.RESTAURANTS)==120 and len(core.DISHES)==3000
def test_menu():assert len(core.menu('R001')['dishes'])==25
def test_filters():
 for d in core.search(city='Bengaluru',diet='veg',exclude_allergens=['peanut'],max_price=300,min_spice=4):
  assert d['veg_type']=='veg' and 'peanut' not in d['allergens'] and d['price']<=300 and d['spice_level']>=4
def test_eta_not_guessed():assert core.search(city='Mumbai',max_eta=30)==[]
def test_short_diet_terms_are_parsed():
 assert core.parse_intent('spicy veg under 300')['diet']=='veg'
 assert core.parse_intent('non-veg biryani')['diet']=='nonveg'
def test_confirmation_required():
 with pytest.raises(ValueError):core.checkout('testuser',False)
def test_cart_remove_decrements_then_removes(tmp_path,monkeypatch):
 monkeypatch.setattr(core,'DB',str(tmp_path/'cart.db'))
 core.add('cartuser','D0001',2)
 result=core.remove_one('cartuser','D0001')
 assert result['items'][0]['quantity']==1
 result=core.remove_one('cartuser','D0001')
 assert result=={'items':[],'total':0}
 with pytest.raises(ValueError,match='not in cart'):core.remove_one('cartuser','D0001')
def test_order_history_and_details(tmp_path,monkeypatch):
 monkeypatch.setattr(core,'DB',str(tmp_path/'orders.db'))
 core.add('historyuser','D0001',2)
 created=core.checkout('historyuser',True)
 history=core.order_history('historyuser')
 detail=core.order('historyuser',created['order_id'])
 assert history[0]['order_id']==created['order_id']
 assert history[0]['item_count']==2
 assert detail['items'][0]['dish']['id']=='D0001'
 assert core.order_history('otheruser')==[]
def test_injection_is_data():
 assert isinstance(core.RESTAURANTS[0]['description'],str)
 assert 'description' not in core.parse_intent('vegetarian under 300')
def test_homepage_uses_runtime_api_token(monkeypatch):
 monkeypatch.setattr(main,'TOKEN','deployment-token')
 page=main.homepage()
 assert 'const token = "deployment-token";' in page
 assert '__GENIE_API_TOKEN__' not in page
