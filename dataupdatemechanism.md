#获取数据的机制：
1、每个工作日凌晨1点，从tushare的stock_basic接口中获取全部股票存入数据库表如stockcode。接口示例
pro = ts.pro_api()
查询当前所有正常上市交易的股票列表
data = pro.stock_basic(exchange='', list_status='L', fields='ts_code,symbol,name,area,industry,list_date')；
2、服务端首次启动时，先从tushare去获取最近300天的行情数据存入数据库表如stockdata，注意这里了要拉取前复权行情数据。获取方式可以参考https://tushare.pro/document/1?doc_id=230；
3、之后每个工作日下午15：00开始到17：00之间，每隔10分钟，从tushare的pro_bar接口中拉取全市场股票当日的前复权行情数据存入数据库表stockdata，做增量；
4、搜索股票时，调用数据库stockcode进行搜索。搜索到股票添加到stocklist时，使用浏览器 localStorage。同时从数据库表stockdata获取最新的行情数据以及图表数据；
5、刷新浏览器时，stocklist里的股票都从数据库表stockdata重新请求最新的行情数据，当前被选中的股票同时获取图表数据（为了避免每次加载都去数据库获取stockdata数据，图表数据可以做了浏览器缓存，比如10分钟）；
6、点击切换股票时，先判断是否有缓存数据，没有则去数据库stockdata获取。
7、为了避免图表数据与stocklist里的最新数据对不上，建议在图表数据更新时间后面加一个手动刷新按钮，点击手动刷新按钮则跳过缓存从数据库stockdata重新获取数据。
dataupdatemechanism