"""
Bill Analysis Crew for electricity bill interpretation and recommendations.
Extracts bill data, analyzes consumption patterns, and generates personalized insights.
"""

from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from app.tools.bill_tools import bill_ocr_tool, bill_data_parser, historical_comparison
from app.tools.main_llm import basic_llm


@CrewBase
class BillAnalysisCrew():
    """Crew for analyzing electricity bills and generating recommendations."""
    
    agents_config = 'config/agents.yaml'
    tasks_config = 'config/tasks.yaml'
    
    @agent
    def bill_extractor(self) -> Agent:
        """Agent responsible for extracting data from bill images."""
        return Agent(
            config=self.agents_config['bill_extractor'],
            verbose=True,
            llm=basic_llm,
            tools=[bill_ocr_tool, bill_data_parser],
        )
    
    @agent
    def bill_analyzer(self) -> Agent:
        """Agent responsible for analyzing extracted data and generating insights."""
        return Agent(
            config=self.agents_config['bill_analyzer'],
            verbose=True,
            llm=basic_llm,
            tools=[historical_comparison],
        )
    
    @task
    def data_extraction_task(self) -> Task:
        """Task to extract data from the bill image."""
        return Task(
            config=self.tasks_config['data_extraction_task'],
            agent=self.bill_extractor(),
        )
    
    @task
    def bill_analysis_task(self) -> Task:
        """Task to analyze the extracted bill data."""
        return Task(
            config=self.tasks_config['bill_analysis_task'],
            agent=self.bill_analyzer(),
        )
    
    @crew
    def crew(self) -> Crew:
        """Create the bill analysis crew."""
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            verbose=True,
        )
