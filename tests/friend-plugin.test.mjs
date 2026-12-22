import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { makeHandler } from '../app/napcat/plugin/index.mjs';

test('friend history uses the group-grade filtered native query with a C2C peer', async () => {
  const historyCalls=[];
  const seqCalls=[];
  const core={
    selfInfo:{uin:'123',nick:'me'},
    apis:{FriendApi:{getBuddyV2SimpleInfoMap:async()=>new Map([
      ['u_friend',{coreInfo:{uin:'456',uid:'u_friend',nick:'Nickname',remark:'Remark'},baseInfo:{phoneNum:'private'}}],
      ['bad',{coreInfo:{uin:'bad',uid:'u_bad'}}],
    ])}},
    context:{session:{getMsgService:()=>({
      queryMsgsWithFilterEx:async(...args)=>{historyCalls.push(args);return {result:0,msgList:[]}},
      getMsgsBySeqAndCount:async(...args)=>{seqCalls.push(args);return {result:0,msgList:[]}},
      getAioFirstViewLatestMsgs:async()=>{throw new Error('annual capture must not use conversation preview')},
    })}},
  };
  const server=http.createServer(makeHandler(core,'friend-token'));
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const url=`http://127.0.0.1:${server.address().port}`;
  const headers={'Authorization':'Bearer friend-token','Content-Type':'application/json'};
  const query=body=>fetch(url+'/query',{method:'POST',headers,body:JSON.stringify({account:'123',...body})});
  try{
    const friends=(await (await query({op:'friends'})).json()).result;
    assert.deepEqual(friends,[{id:'456',uid:'u_friend',nickname:'Nickname',remark:'Remark'}]);
    assert.equal('baseInfo' in friends[0],false);
    const response=await query({op:'friendHistory',uid:'u_friend',start:1735660800,end:1767196799,cursor:'0',count:500});
    assert.equal(response.status,200);
    assert.deepEqual((await response.json()).result.msgList,[]);
    assert.deepEqual(historyCalls[0],['0','0','0',{
      chatInfo:{chatType:1,peerUid:'u_friend',guildId:''},filterMsgType:[],filterSendersUid:[],
      filterMsgFromTime:'1735660800',filterMsgToTime:'1767196799',
      isReverseOrder:false,isIncludeCurrent:true,pageLimit:500,
    }]);
    await query({op:'friendHistory',uid:'u_friend',start:1735660800,end:1767196799,cursor:'88',ascending:true,count:100});
    assert.equal(historyCalls[1][2],'88');
    assert.equal(historyCalls[1][3].isReverseOrder,true);
    await query({op:'friendHistory',uid:'u_friend',start:1735660800,end:1767196799,cursor:'88',mode:'seq',count:500});
    assert.deepEqual(seqCalls[0],[{chatType:1,peerUid:'u_friend',guildId:''},'88',500,true,false]);
    assert.equal((await query({op:'friendHistory',uid:'u_friend',start:20,end:10})).status,502);
  }finally{server.closeAllConnections();await new Promise(resolve=>server.close(resolve))}
});

test('native friend-history failures are propagated instead of becoming a fake empty year', async () => {
  const core={selfInfo:{uin:'123'},apis:{},context:{session:{getMsgService:()=>({
    queryMsgsWithFilterEx:async()=>{throw new Error('QQ history failed with code 2001005')},
  })}}};
  const server=http.createServer(makeHandler(core,'token'));
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  try{
    const response=await fetch(`http://127.0.0.1:${server.address().port}/query`,{method:'POST',headers:{Authorization:'Bearer token'},
      body:JSON.stringify({op:'friendHistory',account:'123',uid:'u_friend',start:1735660800,end:1767196799,cursor:'0'})});
    assert.equal(response.status,502);
  }finally{server.closeAllConnections();await new Promise(resolve=>server.close(resolve))}
});
