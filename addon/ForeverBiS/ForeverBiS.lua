local events=CreateFrame("Frame")
local db,box,panel,lastBoss,bossAt
local function clean(s)
 return (tostring(s or ""):gsub("[,;|%c]"," "))
end
local function item(link)
 return link and link:match("item:(%d+)")
end
local function snapshot()
 local out={"FB1", "C,"..clean(UnitName("player"))..","..select(2,UnitClass("player"))}
 for i=1,18 do
  local id=GetInventoryItemID("player",i)
  if id and id>0 then out[#out+1]="G,"..i..","..id end
 end
 if IsInRaid() then
  for i=1,GetNumGroupMembers() do
   local name,_,group,_,_,class=GetRaidRosterInfo(i)
   if not name or not class or not group then return nil end
   out[#out+1]="R,"..group..","..clean(name)..","..class
  end
 end
 for _,row in ipairs(db.loot) do out[#out+1]=row end
 return table.concat(out,";")..";END,"..(#out-1)
end
local function receive(s)
 local kind,body=s:match("^%s*FB1;([BR]);([%d,:]*);END%s*$")
 if not kind or #s>12000 then return false end
 local nextSet={}
 if body~="" then
  for entry in (body..","):gmatch("(.-),") do
   local id,rank=entry:match("^([1-9]%d*):(%d)$")
   if not id or #id>9 or nextSet[id] or (kind=="B" and not rank:match("^[123]$")) or (kind=="R" and not rank:match("^[01]$")) then return false end
   nextSet[id]=rank
  end
 end
 db[kind]=nextSet
 return true
end
local function tooltip(t)
 if not db or not t.GetItem then return end
 local _,link=t:GetItem()
 local id=item(link)
 if not id then return end
 local rank=db.B[id]
 if rank then t:AddLine("Forever BiS - Prio "..rank,0.3,1,0.6) end
 if db.R[id] then t:AddLine(db.R[id]=="0" and "Hard Reserve" or "Soft Reserve",1,0.8,0.2) end
end
local function open()
 if not panel then
  panel=CreateFrame("Frame","ForeverBiSWindow",UIParent)
  panel:SetSize(490,146)
  panel:SetPoint("CENTER")
  panel:SetFrameStrata("DIALOG")
  local bg=panel:CreateTexture(nil,"BACKGROUND")
  bg:SetAllPoints()
  bg:SetColorTexture(0.06,0.08,0.12,0.98)
  local title=panel:CreateFontString(nil,"OVERLAY","GameFontNormal")
  title:SetPoint("TOP",0,-14)
  title:SetText("Forever BiS  |  Strg+C zum Kopieren  /  Website-Code mit Strg+V")
  box=CreateFrame("EditBox",nil,panel,"InputBoxTemplate")
  box:SetSize(440,30)
  box:SetPoint("CENTER",0,10)
  box:SetMaxLetters(32000)
  box:SetAutoFocus(false)
  box:SetScript("OnEscapePressed",function() panel:Hide() end)
  local function button(x,label,fn)
   local b=CreateFrame("Button",nil,panel,"UIPanelButtonTemplate")
   b:SetPoint("BOTTOM",x,16)
   b:SetSize(146,28)
   b:SetText(label)
   b:SetScript("OnClick",fn)
  end
  button(-152,"Snapshot",function() open() end)
  button(0,"Code anwenden",function()
   if receive(box:GetText()) then print("Forever BiS - entsprechende Markierungen ersetzt.") panel:Hide()
   else print("Forever BiS - Code ungueltig. Keine Aenderung.") end
  end)
  button(152,"Schliessen",function() panel:Hide() end)
  table.insert(UISpecialFrames,"ForeverBiSWindow")
 end
 panel:Show()
 box:SetText(snapshot() or "Raid noch nicht geladen. Snapshot erneut versuchen.")
 box:SetFocus()
 box:HighlightText()
end
local function recipient(msg)
 local plain=msg:gsub("|c%x%x%x%x%x%x%x%x",""):gsub("|r",""):gsub("|Hplayer:.-|h%[(.-)%]|h","%1")
 if plain:match("^You receive ") or plain:match("^Ihr erhaltet ") or plain:match("^Du erhältst ") then return UnitName("player") end
 return plain:match("^(%S+) receives ") or plain:match("^(%S+) erhält ") or ""
end
events:RegisterEvent("PLAYER_LOGIN")
events:SetScript("OnEvent",function(_,event,a,b,c,d,e)
 if event=="PLAYER_LOGIN" then
  ForeverBiSDB=ForeverBiSDB or {B={},R={},loot={}}
  db=ForeverBiSDB
  SLASH_FOREVERBIS1="/fbis"
  SlashCmdList.FOREVERBIS=function(cmd)
   if cmd=="start" then db.record=true lastBoss=nil print("Forever BiS - Raidloot aktiv.")
   elseif cmd=="stop" then db.record=false print("Forever BiS - Raidloot pausiert.")
   elseif cmd=="clear" then db.R={} print("Forever BiS - Reservierungen entfernt.")
   else open() end
  end
  if TooltipDataProcessor and Enum and Enum.TooltipDataType then
   TooltipDataProcessor.AddTooltipPostCall(Enum.TooltipDataType.Item,tooltip)
  else
   for _,t in ipairs({GameTooltip,ItemRefTooltip}) do
    if t:HasScript("OnTooltipSetItem") then t:HookScript("OnTooltipSetItem",tooltip) end
   end
  end
  events:RegisterEvent("CHAT_MSG_LOOT")
  events:RegisterEvent("ENCOUNTER_END")
  events:RegisterEvent("PLAYER_LEAVING_WORLD")
 elseif event=="PLAYER_LEAVING_WORLD" then lastBoss=nil
 elseif event=="ENCOUNTER_END" then
  lastBoss=e==1 and b or nil
  bossAt=time()
 elseif event=="CHAT_MSG_LOOT" and db.record and IsInRaid() then
  local id=item(a)
  if not id then return end
  local now=time()
  local boss=lastBoss and now-bossAt<300 and lastBoss or ""
  table.insert(db.loot,table.concat({"L",now,id,clean(recipient(a)),clean(boss)},","))
  if #db.loot>100 then table.remove(db.loot,1) end
 end
end)
