local calls,buttons={},{}
local stub=setmetatable({}, {__index=function(_,k)
 return function(self,a,b)
  if k=="SetScript" then calls[a]=b end
  if k=="CreateTexture" or k=="CreateFontString" then return self end
  if k=="SetText" then self.text=a end
  if k=="GetText" then return self.text end
 end
end})
function CreateFrame(kind)
 local f=setmetatable({},getmetatable(stub))
 if kind=="EditBox" then box=f end
 if kind=="Button" then f.SetScript=function(self,_,fn) buttons[self.text]=fn end end
 return f
end
SlashCmdList={} UISpecialFrames={}
TooltipDataProcessor={AddTooltipPostCall=function(_,fn) tooltip=fn end}
Enum={TooltipDataType={Item=1}}
function UnitName() return "Danny" end
function UnitClass() return "Magier","MAGE" end
function IsInRaid() return true end
function GetNumGroupMembers() return 1 end
function GetRaidRosterInfo() return "Danny",0,2,60,"Magier","MAGE" end
function GetInventoryItemID(_,slot) if slot==1 then return 647 end end
function time() return 1800000000 end
dofile("addon/ForeverBiS/ForeverBiS.lua")
local fire=calls.OnEvent
fire(nil,"PLAYER_LOGIN")
local run=SlashCmdList.FOREVERBIS
local msg="You receive loot: |Hitem:647:0|h[Hat]|h."
fire(nil,"CHAT_MSG_LOOT",msg)
assert(#ForeverBiSDB.loot==0)
run("start")
fire(nil,"ENCOUNTER_END",1,"Boss",1,20,1)
fire(nil,"CHAT_MSG_LOOT",msg)
run("stop")
fire(nil,"CHAT_MSG_LOOT",msg)
run("")
assert(box.text=="FB1;C,Danny,MAGE;G,1,647;R,2,Danny,MAGE;L,1800000000,647,Danny,Boss;END,4",box.text)
print(box.text)
for _,s in ipairs({"FB1;B;647:1;END","FB1;R;647:0;END","FB1;B;647:2,;END","FB1;B;647:3"}) do
 box.text=s
 buttons["Code anwenden"]()
end
assert(ForeverBiSDB.B["647"]=="1" and ForeverBiSDB.R["647"]=="0")
local lines={}
tooltip({GetItem=function() return "Hat","item:647" end,AddLine=function(_,s) table.insert(lines,s) end})
assert(#lines==2 and lines[2]=="Hard Reserve")
run("clear")
assert(not next(ForeverBiSDB.R) and ForeverBiSDB.B["647"])
run("start")
for i=1,105 do fire(nil,"CHAT_MSG_LOOT","Anna erhält Beute: |Hitem:647:0|h[Helm]|h.") end
assert(#ForeverBiSDB.loot==100 and ForeverBiSDB.loot[100]:find("Anna"))
print("Companion OK")
