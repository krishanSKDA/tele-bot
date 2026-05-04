import inspect
import langchain.agents
print(langchain.agents.__file__)
print(hasattr(langchain.agents,'create_agent'))
print(inspect.getsource(langchain.agents.create_agent)[:1600])
